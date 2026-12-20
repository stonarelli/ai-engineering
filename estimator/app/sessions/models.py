"""In-process data structures for the conversational estimator.

Design notes
------------
- ``ConversationHistory.to_messages_list()`` rebuilds the system prompt from
  current project facts on every call, outside the sliding window.
- ``ProjectMetadata`` uses ``Optional`` fields so an empty metadata block is a
  legitimate first-turn state. Merging is additive for the technology list and
  overwrite for scalar fields (see ``merge_with``).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.config import MAX_TURNS
from app.prompts.loader import render_conversational_prompt
from app.schemas.estimation import DetailLevel, OutputFormat, ProjectType

Role = Literal["user", "assistant"]


class Message(BaseModel):
    """One message in the conversation history. The system prompt is NOT a
    Message — it lives outside the history because it is re-rendered each
    turn from the current ``ProjectMetadata``."""

    role: Role
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ConversationHistory(BaseModel):
    """A sliding window of user/assistant pairs.

    ``max_turns`` counts pairs (user+assistant). When the window is exceeded,
    the oldest pairs are dropped from the front. The window invariant is
    enforced on construction and after every ``append``.
    """

    max_turns: int = Field(default=MAX_TURNS, ge=1)
    messages: list[Message] = Field(default_factory=list)

    def model_post_init(self, __context: object) -> None:
        """Apply the same window when loading an existing history."""
        for index, message in enumerate(self.messages):
            expected = "user" if index % 2 == 0 else "assistant"
            if message.role != expected:
                raise ValueError(f"Expected {expected} at message {index}")
        if len(self.messages) % 2:
            raise ValueError("History must contain complete turns")
        self._trim()

    def append(self, *, user: str, assistant: str) -> None:
        """Add one turn (user message + assistant message) and trim the window."""
        turn = [Message(role="user", content=user), Message(role="assistant", content=assistant)]
        self.messages.extend(turn)
        self._trim()

    def to_messages(self) -> list[dict[str, str]]:
        """Return only completed turns in chronological order."""
        return [{"role": m.role, "content": m.content} for m in self.messages]

    def to_messages_list(
        self,
        *,
        project_metadata: ProjectMetadata,
        transcript: str,
        project_type: ProjectType = ProjectType.WEB_SAAS,
        detail_level: DetailLevel = DetailLevel.MEDIUM,
        output_format: OutputFormat = OutputFormat.PHASES_TABLE,
        version: str = "v2",
    ) -> list[dict[str, str]]:
        """Build the LLM request without storing the pending turn in history."""
        system, user = render_conversational_prompt(
            description=transcript,
            project_type=project_type,
            detail_level=detail_level,
            output_format=output_format,
            metadata=project_metadata,
            version=version,
        )
        return [
            {"role": "system", "content": system},
            *self.to_messages(),
            {"role": "user", "content": user},
        ]

    def _trim(self) -> None:
        del self.messages[: -(self.max_turns * 2)]


class ProjectMetadata(BaseModel):
    """Facts about the project under discussion, kept across turns.

    All fields are optional: on the first turn the LLM has not yet committed
    to a project name, team size, technology list or scope. The metadata
    extractor populates them turn by turn.
    """

    project_name: str | None = Field(default=None, max_length=120)
    assumed_team_size: int | None = Field(default=None, ge=1, le=50)
    mentioned_technologies: list[str] = Field(default_factory=list)
    agreed_scope: str | None = Field(default=None, max_length=2000)

    def is_empty(self) -> bool:
        return (
            self.project_name is None
            and self.assumed_team_size is None
            and not self.mentioned_technologies
            and self.agreed_scope is None
        )

    def merge_with(self, update: "ProjectMetadata") -> "ProjectMetadata":
        """Return a new metadata where non-null fields from ``update`` win,
        and ``mentioned_technologies`` is the case-insensitive union.

        Scalar overwrite + list union is the right default here: the extractor
        is allowed to refine the project name or team size as the conversation
        clarifies them, but technologies accumulate (the user adding a new
        stack item shouldn't make the previous ones disappear).
        """
        merged_tech = list(self.mentioned_technologies)
        seen = {t.lower() for t in merged_tech}
        for tech in update.mentioned_technologies:
            if tech.lower() not in seen:
                merged_tech.append(tech)
                seen.add(tech.lower())

        return ProjectMetadata(
            project_name=update.project_name or self.project_name,
            assumed_team_size=update.assumed_team_size or self.assumed_team_size,
            mentioned_technologies=merged_tech,
            agreed_scope=update.agreed_scope or self.agreed_scope,
        )


class Session(BaseModel):
    """A conversational estimation session.

    Lives in memory of the FastAPI process. State is lost on restart, which is
    intentional for the exercise — persistence enters with the live session's
    advanced topics.
    """

    session_id: str = Field(default_factory=lambda: str(uuid4()))
    history: ConversationHistory = Field(default_factory=ConversationHistory)
    metadata: ProjectMetadata = Field(default_factory=ProjectMetadata)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

"""Request and response models for the estimation endpoint.

The Session 4 contract is intentionally narrow: a typed form-style request
(description plus three categorical knobs) maps to a free-text response. The
output stays opaque on purpose; structured output, guardrails and semantic
caching land in later sessions.
"""

from enum import Enum

from pydantic import BaseModel, Field


class ProjectType(str, Enum):
    MOBILE_APP = "mobile_app"
    WEB_SAAS = "web_saas"
    INTERNAL_TOOL = "internal_tool"
    DATA_PIPELINE = "data_pipeline"


class DetailLevel(str, Enum):
    SUMMARY = "summary"
    MEDIUM = "medium"
    DETAILED = "detailed"


class OutputFormat(str, Enum):
    PHASES_TABLE = "phases_table"
    LINE_ITEMS = "line_items"
    NARRATIVE = "narrative"


class EstimationRequest(BaseModel):
    """Typed payload for the estimation form."""

    description: str = Field(min_length=20, max_length=2000)
    project_type: ProjectType
    detail_level: DetailLevel
    output_format: OutputFormat


class TranscriptionEstimationRequest(EstimationRequest):
    """Payload for the versioned API, which also accepts full transcriptions."""

    description: str = Field(
        min_length=20,
        max_length=80000,
        description="Free-text description or transcription of the project to estimate.",
    )


class EstimationResponse(BaseModel):
    """Estimation rendered as free text, plus the prompt version that produced it."""

    text: str = Field(description="Estimation rendered by the LLM as free text.")
    prompt_version: str = Field(description="Identifier of the prompt template used.")


class StreamEstimationMetrics(BaseModel):
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    cache_hit: bool = False

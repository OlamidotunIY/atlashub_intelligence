from typing import Any, Literal

from pydantic import BaseModel, Field

from atlashub_intelligence.shared.domain.models import ModelTierLevel


class AgentTurnRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=8000)
    input_mode: Literal["text", "voice"] = "text"
    correlation_id: str | None = None
    max_allowed_tier: ModelTierLevel = "high"
    preloaded_context: dict[str, Any] | None = None
    permitted_tools: list[dict[str, Any]] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

from typing import Any, Literal

from pydantic import BaseModel, Field

from atlashub_intelligence.shared.domain.models import ModelTierLevel, PrincipalContextClaims


class AgentTurnInput(BaseModel):
    conversation_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=8000)
    input_mode: Literal["text", "voice"] = "text"
    principal_context: PrincipalContextClaims
    raw_principal_context_token: str | None = None
    correlation_id: str | None = None
    max_allowed_tier: ModelTierLevel = "high"
    preloaded_context: dict[str, Any] | None = None
    permitted_tools: list[dict[str, Any]] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

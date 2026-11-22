from typing import Any, Literal

from pydantic import BaseModel, Field

from atlashub_intelligence.shared.domain.models import ChatMessage


class AgentContext(BaseModel):
    user_name: str | None = None
    org_name: str | None = None
    org_country: str | None = None
    base_currency: str | None = None
    billing_tier: str = "unknown"
    payment_environment: Literal["TEST", "LIVE"] | None = None
    permissions: list[str] = Field(default_factory=list)
    conversation_summary: str | None = None
    recent_messages: list[ChatMessage] = Field(default_factory=list)
    workspace_summary: dict[str, Any] = Field(default_factory=dict)
    hydrated_from_backend: bool = False

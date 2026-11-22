from typing import Any

from pydantic import BaseModel, Field


class ProposeActionRequest(BaseModel):
    conversation_id: str | None = None
    tool_id: str = Field(min_length=1, max_length=128)
    tool_version: str = "1.0.0"
    arguments: dict[str, Any] = Field(default_factory=dict)
    parameters_schema: dict[str, Any] | None = None
    declared_risk: str | None = None
    required_permission: str | None = None
    human_summary: str | None = None
    idempotency_key: str | None = None

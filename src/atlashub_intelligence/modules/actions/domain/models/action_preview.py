from typing import Any

from pydantic import BaseModel, Field


class ActionDryRunPreview(BaseModel):
    summary: str
    affected_entities: list[str] = Field(default_factory=list)
    estimated_impact: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    reversible: bool = False
    requires_step_up_auth: bool = True

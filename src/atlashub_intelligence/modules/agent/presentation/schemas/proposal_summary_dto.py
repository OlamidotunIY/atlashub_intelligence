from typing import Any

from pydantic import BaseModel, Field


class ProposalSummaryDto(BaseModel):
    proposal_id: str
    tool_name: str
    human_summary: str
    status: str = "PROPOSED"
    risk_level: str = "HIGH"
    arguments: dict[str, Any] = Field(default_factory=dict)

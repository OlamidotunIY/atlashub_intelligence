from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from atlashub_intelligence.modules.actions.domain.models.action_preview import ActionDryRunPreview
from atlashub_intelligence.modules.actions.domain.models.action_proposal_status import (
    ActionProposalStatus,
)
from atlashub_intelligence.modules.actions.domain.models.action_risk_tier import ActionRiskTier


class ActionProposal(BaseModel):
    proposal_id: str
    conversation_id: str
    org_id: str
    created_by_user_id: str
    tool_id: str
    tool_version: str = "1.0.0"
    risk_tier: ActionRiskTier = "HIGH_RISK"
    arguments: dict[str, Any] = Field(default_factory=dict)
    arguments_hash: str
    idempotency_key: str
    human_summary: str
    preview: ActionDryRunPreview
    status: ActionProposalStatus = "AWAITING_APPROVAL"
    requires_maker_checker: bool = False
    required_permission: str | None = None
    approved_by_user_id: str | None = None
    approved_action_id: str | None = None
    rejected_reason: str | None = None
    execution_id: str | None = None
    execution_result: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    expires_at: datetime
    updated_at: datetime

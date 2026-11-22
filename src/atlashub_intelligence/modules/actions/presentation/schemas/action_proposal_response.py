from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from atlashub_intelligence.modules.actions.domain.models import (
    ActionDryRunPreview,
    ActionExecutionOutcome,
    ActionProposal,
    ActionProposalStatus,
    ActionRiskTier,
)


class ActionProposalResponse(BaseModel):
    proposal_id: str
    conversation_id: str
    org_id: str
    created_by_user_id: str
    tool_id: str
    tool_version: str
    risk_tier: ActionRiskTier
    arguments: dict[str, Any] = Field(default_factory=dict)
    arguments_hash: str
    idempotency_key: str
    human_summary: str
    preview: ActionDryRunPreview
    status: ActionProposalStatus
    requires_maker_checker: bool
    approved_by_user_id: str | None = None
    approved_action_id: str | None = None
    rejected_reason: str | None = None
    execution_id: str | None = None
    execution_result: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    expires_at: datetime
    updated_at: datetime
    outcome: ActionExecutionOutcome | None = None

    @classmethod
    def from_domain(
        cls,
        proposal: ActionProposal,
        *,
        outcome: ActionExecutionOutcome | None = None,
    ) -> "ActionProposalResponse":
        return cls(
            proposal_id=proposal.proposal_id,
            conversation_id=proposal.conversation_id,
            org_id=proposal.org_id,
            created_by_user_id=proposal.created_by_user_id,
            tool_id=proposal.tool_id,
            tool_version=proposal.tool_version,
            risk_tier=proposal.risk_tier,
            arguments=proposal.arguments,
            arguments_hash=proposal.arguments_hash,
            idempotency_key=proposal.idempotency_key,
            human_summary=proposal.human_summary,
            preview=proposal.preview,
            status=proposal.status,
            requires_maker_checker=proposal.requires_maker_checker,
            approved_by_user_id=proposal.approved_by_user_id,
            approved_action_id=proposal.approved_action_id,
            rejected_reason=proposal.rejected_reason,
            execution_id=proposal.execution_id,
            execution_result=proposal.execution_result,
            error_message=proposal.error_message,
            created_at=proposal.created_at,
            expires_at=proposal.expires_at,
            updated_at=proposal.updated_at,
            outcome=outcome,
        )

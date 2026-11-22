import uuid
from datetime import UTC, datetime

from atlashub_intelligence.modules.actions.domain.models import (
    ActionExecutionOutcome,
    ActionProposal,
)
from atlashub_intelligence.modules.actions.domain.policies import ApprovalGatePolicy
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims

from .execute_approved_action import ExecuteApprovedActionUseCase


class ApproveActionProposalUseCase:
    """Approves an ActionProposal after dual-gate policy checks and optionally executes it."""

    def __init__(
        self,
        *,
        store: ActionProposalStorePort,
        execute_use_case: ExecuteApprovedActionUseCase,
        gate_policy: ApprovalGatePolicy | None = None,
    ) -> None:
        self._store = store
        self._execute_use_case = execute_use_case
        self._gate_policy = gate_policy or ApprovalGatePolicy()

    async def execute(
        self,
        *,
        proposal_id: str,
        approver: PrincipalContextClaims,
        raw_principal_context_token: str | None,
        correlation_id: str,
        execute_immediately: bool = True,
    ) -> tuple[ActionProposal, ActionExecutionOutcome | None]:
        proposal = await self._store.get_by_id(proposal_id=proposal_id)
        if proposal is None:
            raise AuthorizationError(f"Action proposal '{proposal_id}' was not found.")

        self._gate_policy.validate_approval(proposal=proposal, approver=approver)

        approved = proposal.model_copy(
            update={
                "status": "APPROVED",
                "approved_by_user_id": approver.user_id,
                "approved_action_id": f"apv-{uuid.uuid4().hex[:16]}",
                "updated_at": datetime.now(UTC),
            }
        )
        await self._store.save(approved)

        if not execute_immediately:
            return approved, None

        outcome = await self._execute_use_case.execute(
            proposal_id=approved.proposal_id,
            executor=approver,
            raw_principal_context_token=raw_principal_context_token,
            correlation_id=correlation_id,
        )
        latest = await self._store.get_by_id(proposal_id=approved.proposal_id)
        return (latest or approved), outcome

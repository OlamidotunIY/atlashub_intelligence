from datetime import UTC, datetime

from atlashub_intelligence.modules.actions.domain.models import ActionProposal
from atlashub_intelligence.modules.actions.domain.policies import ApprovalGatePolicy
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class RejectActionProposalUseCase:
    """Marks a pending ActionProposal as rejected by an authorized tenant actor."""

    def __init__(
        self,
        *,
        store: ActionProposalStorePort,
        gate_policy: ApprovalGatePolicy | None = None,
    ) -> None:
        self._store = store
        self._gate_policy = gate_policy or ApprovalGatePolicy()

    async def execute(
        self,
        *,
        proposal_id: str,
        actor: PrincipalContextClaims,
        reason: str | None = None,
    ) -> ActionProposal:
        proposal = await self._store.get_by_id(proposal_id=proposal_id)
        if proposal is None:
            raise AuthorizationError(f"Action proposal '{proposal_id}' was not found.")

        self._gate_policy.validate_rejection(proposal=proposal, actor=actor)
        rejected = proposal.model_copy(
            update={
                "status": "REJECTED",
                "rejected_reason": (reason or "Rejected by operator.").strip(),
                "updated_at": datetime.now(UTC),
            }
        )
        return await self._store.save(rejected)

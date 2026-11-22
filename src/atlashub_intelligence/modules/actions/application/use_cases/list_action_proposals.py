from atlashub_intelligence.modules.actions.domain.models import (
    ActionProposal,
    ActionProposalStatus,
)
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ListActionProposalsUseCase:
    """Lists and fetches ActionProposals scoped strictly to the principal's organization."""

    def __init__(self, *, store: ActionProposalStorePort) -> None:
        self._store = store

    async def list_for_principal(
        self,
        *,
        principal: PrincipalContextClaims,
        conversation_id: str | None = None,
        status: ActionProposalStatus | None = None,
    ) -> list[ActionProposal]:
        if not principal.org_id:
            return []
        return await self._store.list_for_org(
            org_id=principal.org_id,
            conversation_id=conversation_id,
            status=status,
        )

    async def get_for_principal(
        self,
        *,
        proposal_id: str,
        principal: PrincipalContextClaims,
    ) -> ActionProposal:
        proposal = await self._store.get_by_id(proposal_id=proposal_id)
        if proposal is None or not principal.org_id or proposal.org_id != principal.org_id:
            raise AuthorizationError(f"Action proposal '{proposal_id}' was not found.")
        return proposal

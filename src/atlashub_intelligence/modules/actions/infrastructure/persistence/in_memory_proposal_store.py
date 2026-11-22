from atlashub_intelligence.modules.actions.domain.models import (
    ActionProposal,
    ActionProposalStatus,
)
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort


class InMemoryActionProposalStore(ActionProposalStorePort):
    """Thread-safe in-memory store with (org_id, idempotency_key) deduplication."""

    def __init__(self) -> None:
        self._proposals: dict[str, ActionProposal] = {}
        self._idempotency_index: dict[tuple[str, str], str] = {}

    async def save(self, proposal: ActionProposal) -> ActionProposal:
        self._proposals[proposal.proposal_id] = proposal
        self._idempotency_index[(proposal.org_id, proposal.idempotency_key)] = (
            proposal.proposal_id
        )
        return proposal

    async def get_by_id(self, *, proposal_id: str) -> ActionProposal | None:
        return self._proposals.get(proposal_id)

    async def find_by_idempotency_key(
        self,
        *,
        org_id: str,
        idempotency_key: str,
    ) -> ActionProposal | None:
        existing_id = self._idempotency_index.get((org_id, idempotency_key))
        if existing_id is None:
            return None
        return self._proposals.get(existing_id)

    async def list_for_org(
        self,
        *,
        org_id: str,
        conversation_id: str | None = None,
        status: ActionProposalStatus | None = None,
    ) -> list[ActionProposal]:
        results = [
            prop
            for prop in self._proposals.values()
            if prop.org_id == org_id
            and (conversation_id is None or prop.conversation_id == conversation_id)
            and (status is None or prop.status == status)
        ]
        results.sort(key=lambda item: item.created_at, reverse=True)
        return results

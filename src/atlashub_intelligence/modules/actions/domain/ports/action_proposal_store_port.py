from abc import ABC, abstractmethod

from atlashub_intelligence.modules.actions.domain.models import (
    ActionProposal,
    ActionProposalStatus,
)


class ActionProposalStorePort(ABC):
    """Port for persisting and deduplicating organization-scoped action proposals."""

    @abstractmethod
    async def save(self, proposal: ActionProposal) -> ActionProposal:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(self, *, proposal_id: str) -> ActionProposal | None:
        raise NotImplementedError

    @abstractmethod
    async def find_by_idempotency_key(
        self,
        *,
        org_id: str,
        idempotency_key: str,
    ) -> ActionProposal | None:
        raise NotImplementedError

    @abstractmethod
    async def list_for_org(
        self,
        *,
        org_id: str,
        conversation_id: str | None = None,
        status: ActionProposalStatus | None = None,
    ) -> list[ActionProposal]:
        raise NotImplementedError

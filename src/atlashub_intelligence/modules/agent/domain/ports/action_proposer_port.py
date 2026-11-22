from abc import ABC, abstractmethod
from typing import Any

from atlashub_intelligence.modules.agent.domain.models import ProposalSummary, ToolSpec
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ActionProposerPort(ABC):
    """Port enabling the agent turn loop to persist dry-run action proposals."""

    @abstractmethod
    async def create_proposal(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        human_summary: str | None = None,
    ) -> ProposalSummary:
        raise NotImplementedError

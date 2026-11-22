from abc import ABC, abstractmethod
from typing import Any

from atlashub_intelligence.modules.agent.domain.models import AgentContext
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ContextBuilderPort(ABC):
    """Hydrates tenant, user, workspace, and conversation context for an agent turn."""

    @abstractmethod
    async def build(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        raw_principal_context_token: str | None = None,
        correlation_id: str | None = None,
        preloaded_context: dict[str, Any] | None = None,
    ) -> AgentContext:
        raise NotImplementedError

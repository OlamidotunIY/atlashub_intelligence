from abc import ABC, abstractmethod

from atlashub_intelligence.modules.agent.domain.models import Citation
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class KnowledgeRetrieverPort(ABC):
    """Optional hybrid RAG retrieval port (populated by modules/knowledge in Phase 5)."""

    @abstractmethod
    async def retrieve(
        self,
        *,
        query: str,
        principal_context: PrincipalContextClaims,
        top_k: int = 4,
        correlation_id: str | None = None,
    ) -> list[Citation]:
        raise NotImplementedError

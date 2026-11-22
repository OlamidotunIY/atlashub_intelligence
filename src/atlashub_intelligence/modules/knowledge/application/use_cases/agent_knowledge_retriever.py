from atlashub_intelligence.modules.agent.domain.models import Citation
from atlashub_intelligence.modules.agent.domain.ports import KnowledgeRetrieverPort
from atlashub_intelligence.modules.knowledge.domain.policies import KnowledgeInjectionGuard
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims

from .retrieve_knowledge_context import RetrieveKnowledgeContextUseCase


class AgentKnowledgeRetrieverAdapter(KnowledgeRetrieverPort):
    """Bridges the knowledge module into the central LangGraph agent as Citation results."""

    def __init__(
        self,
        *,
        retrieve_use_case: RetrieveKnowledgeContextUseCase,
        injection_guard: KnowledgeInjectionGuard | None = None,
    ) -> None:
        self._retrieve_use_case = retrieve_use_case
        self._guard = injection_guard or KnowledgeInjectionGuard()

    async def retrieve(
        self,
        *,
        query: str,
        principal_context: PrincipalContextClaims,
        top_k: int = 4,
        correlation_id: str | None = None,
    ) -> list[Citation]:
        output = await self._retrieve_use_case.execute(
            query=query,
            org_id=principal_context.org_id,
            top_k=top_k,
        )
        return [
            Citation(
                document_id=passage.document_id,
                title=passage.title,
                source_uri=passage.source_uri,
                excerpt=self._guard.sanitize_excerpt(passage.content, max_chars=500),
            )
            for passage in output.passages
        ]

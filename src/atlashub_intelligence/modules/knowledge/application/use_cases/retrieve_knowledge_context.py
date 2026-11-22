from pydantic import BaseModel, Field

from atlashub_intelligence.modules.knowledge.domain.models import (
    KnowledgeSearchQuery,
    RetrievedPassage,
)
from atlashub_intelligence.modules.knowledge.domain.policies import KnowledgeInjectionGuard
from atlashub_intelligence.modules.knowledge.domain.ports import EmbeddingPort, KnowledgeStorePort
from atlashub_intelligence.shared.domain.errors import AuthorizationError


class KnowledgeRetrievalOutput(BaseModel):
    passages: list[RetrievedPassage] = Field(default_factory=list)
    formatted_context: str = ""


class RetrieveKnowledgeContextUseCase:
    """Performs tenant-isolated hybrid retrieval and formats injection-safe citations."""

    def __init__(
        self,
        *,
        store: KnowledgeStorePort,
        embedder: EmbeddingPort,
        injection_guard: KnowledgeInjectionGuard | None = None,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._guard = injection_guard or KnowledgeInjectionGuard()

    async def execute(
        self,
        *,
        query: str,
        org_id: str | None = None,
        top_k: int = 4,
        doc_types: list[str] | None = None,
    ) -> KnowledgeRetrievalOutput:
        cleaned_org: str | None = None
        if org_id is not None:
            cleaned_org = org_id.strip()
            if not cleaned_org:
                raise AuthorizationError("Knowledge retrieval org_id cannot be blank.")

        cleaned_query = query.strip()
        if not cleaned_query:
            return KnowledgeRetrievalOutput()

        query_vec = await self._embedder.embed_query(cleaned_query)
        passages = await self._store.hybrid_search(
            query=KnowledgeSearchQuery(
                query=cleaned_query,
                org_id=cleaned_org,
                top_k=top_k,
                doc_types=doc_types,
            ),
            query_vector=query_vec,
        )

        # Defense in depth: guarantee no foreign organization passage ever reaches LLM prompts.
        safe_passages = [
            p
            for p in passages
            if p.scope == "global"
            or (cleaned_org is not None and p.org_id is not None and p.org_id == cleaned_org)
        ]
        formatted = self._guard.format_untrusted_context(safe_passages)
        return KnowledgeRetrievalOutput(
            passages=safe_passages,
            formatted_context=formatted,
        )

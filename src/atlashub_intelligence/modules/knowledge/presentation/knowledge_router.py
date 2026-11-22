from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Query, Request

from atlashub_intelligence.modules.knowledge.domain.models import (
    IngestionResult,
    KnowledgeDocumentInput,
)
from atlashub_intelligence.modules.knowledge.presentation.schemas import (
    IngestKnowledgeRequest,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.presentation.http.dependencies import verify_service_auth

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

knowledge_router = APIRouter(
    prefix="/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(verify_service_auth)],
)


@knowledge_router.post("/ingest", response_model=IngestionResult)
async def ingest_document(
    request: Request,
    payload: IngestKnowledgeRequest,
) -> IngestionResult:
    container: AppContainer = request.app.state.container
    effective_org_id = payload.org_id
    principal_header = request.headers.get("x-atlashub-principal-context")
    if principal_header:
        claims = container.principal_context_verifier.verify(principal_header)
        if payload.scope == "organization":
            if not claims.org_id:
                raise AuthorizationError(
                    "Organization document ingestion requires an active org_id."
                )
            effective_org_id = claims.org_id

    return await container.ingest_knowledge_document.execute(
        KnowledgeDocumentInput(
            document_id=payload.document_id,
            org_id=effective_org_id,
            scope=payload.scope,
            doc_type=payload.doc_type,
            title=payload.title,
            source_uri=payload.source_uri,
            content=payload.content,
            content_hash=payload.content_hash,
            version=payload.version,
        )
    )


@knowledge_router.delete("/{document_id}")
async def delete_document(
    request: Request,
    document_id: str,
    org_id: str | None = Query(default=None),
) -> dict[str, int | str]:
    container: AppContainer = request.app.state.container
    effective_org_id = org_id
    principal_header = request.headers.get("x-atlashub-principal-context")
    if principal_header:
        claims = container.principal_context_verifier.verify(principal_header)
        if claims.org_id is not None:
            effective_org_id = claims.org_id

    deleted = await container.delete_knowledge_document.execute(
        document_id=document_id,
        org_id=effective_org_id,
    )
    return {"document_id": document_id, "deleted_chunks": deleted}


@knowledge_router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    request: Request,
    payload: KnowledgeSearchRequest,
) -> KnowledgeSearchResponse:
    container: AppContainer = request.app.state.container
    effective_org_id = payload.org_id
    principal_header = request.headers.get("x-atlashub-principal-context")
    if principal_header:
        claims = container.principal_context_verifier.verify(principal_header)
        effective_org_id = claims.org_id

    result = await container.retrieve_knowledge_context.execute(
        query=payload.query,
        org_id=effective_org_id,
        top_k=payload.top_k,
        doc_types=payload.doc_types,
    )
    return KnowledgeSearchResponse(
        passages=result.passages,
        formatted_context=result.formatted_context,
    )

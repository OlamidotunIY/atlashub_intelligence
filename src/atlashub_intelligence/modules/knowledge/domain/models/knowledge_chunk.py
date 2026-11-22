from pydantic import BaseModel, Field

from atlashub_intelligence.modules.knowledge.domain.models.knowledge_document_input import (
    KnowledgeDocType,
    KnowledgeScope,
)


class KnowledgeChunk(BaseModel):
    chunk_id: str
    document_id: str
    org_id: str | None = None
    scope: KnowledgeScope
    doc_type: KnowledgeDocType
    title: str
    source_uri: str
    chunk_index: int = Field(ge=0)
    content: str
    content_hash: str
    version: int = Field(default=1, ge=1)
    status: str = "indexed"
    embedding: list[float] = Field(default_factory=list)

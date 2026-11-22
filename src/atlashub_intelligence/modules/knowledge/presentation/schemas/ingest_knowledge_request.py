from pydantic import BaseModel, Field

from atlashub_intelligence.modules.knowledge.domain.models import (
    KnowledgeDocType,
    KnowledgeScope,
)


class IngestKnowledgeRequest(BaseModel):
    document_id: str = Field(min_length=1, max_length=128)
    org_id: str | None = None
    scope: KnowledgeScope = "organization"
    doc_type: KnowledgeDocType = "product_guide"
    title: str = Field(min_length=1, max_length=256)
    source_uri: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
    content_hash: str | None = None
    version: int = Field(default=1, ge=1)

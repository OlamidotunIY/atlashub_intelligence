from typing import Literal

from pydantic import BaseModel, Field

KnowledgeScope = Literal["global", "organization"]
KnowledgeDocType = Literal[
    "product_guide",
    "sop_playbook",
    "credit_policy",
    "inventory_rule",
    "help_article",
]


class KnowledgeDocumentInput(BaseModel):
    document_id: str = Field(min_length=1, max_length=128)
    org_id: str | None = None
    scope: KnowledgeScope = "organization"
    doc_type: KnowledgeDocType = "product_guide"
    title: str = Field(min_length=1, max_length=256)
    source_uri: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
    content_hash: str | None = None
    version: int = Field(default=1, ge=1)

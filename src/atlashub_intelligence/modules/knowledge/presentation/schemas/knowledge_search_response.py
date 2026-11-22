from pydantic import BaseModel, Field

from atlashub_intelligence.modules.knowledge.domain.models import RetrievedPassage


class KnowledgeSearchResponse(BaseModel):
    passages: list[RetrievedPassage] = Field(default_factory=list)
    formatted_context: str = ""

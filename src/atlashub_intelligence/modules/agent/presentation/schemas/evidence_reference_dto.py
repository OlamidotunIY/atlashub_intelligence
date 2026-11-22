from pydantic import BaseModel


class EvidenceReferenceDto(BaseModel):
    evidence_type: str
    evidence_id: str
    source_tool: str
    data_as_of: str | None = None

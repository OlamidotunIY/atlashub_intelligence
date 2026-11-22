from pydantic import BaseModel


class IngestionResult(BaseModel):
    document_id: str
    chunk_count: int
    status: str
    index_name: str

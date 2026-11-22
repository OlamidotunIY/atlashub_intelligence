from pydantic import BaseModel, Field


class EvalCategorySummary(BaseModel):
    category: str
    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    accuracy: float = Field(ge=0.0, le=1.0)
    avg_latency_ms: float = Field(ge=0.0)

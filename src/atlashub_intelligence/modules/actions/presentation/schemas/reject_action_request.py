from pydantic import BaseModel, Field


class RejectActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)

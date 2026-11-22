from pydantic import BaseModel


class ApproveActionRequest(BaseModel):
    execute_immediately: bool = True
    correlation_id: str | None = None

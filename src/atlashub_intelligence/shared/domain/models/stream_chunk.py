from pydantic import BaseModel, Field

from atlashub_intelligence.shared.domain.models.token_usage import TokenUsage
from atlashub_intelligence.shared.domain.models.tool_call import ToolCall


class StreamChunk(BaseModel):
    delta_text: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: TokenUsage | None = None
    provider: str | None = None
    model: str | None = None
    finish_reason: str | None = None
    is_final: bool = False

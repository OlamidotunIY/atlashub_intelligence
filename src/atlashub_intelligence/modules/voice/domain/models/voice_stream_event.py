from typing import Any, Literal

from pydantic import BaseModel, Field

VoiceStreamEventType = Literal[
    "status",
    "speaker_risk",
    "transcript",
    "delta",
    "tool",
    "proposal",
    "audio_chunk",
    "done",
    "error",
]


class VoiceStreamEvent(BaseModel):
    event: VoiceStreamEventType
    data: dict[str, Any] = Field(default_factory=dict)

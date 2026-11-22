from typing import Any

from pydantic import BaseModel, Field

from atlashub_intelligence.shared.domain.models import ModelTierLevel


class VoiceTurnRequest(BaseModel):
    conversation_id: str | None = None
    audio_base64: str = Field(min_length=1)
    audio_mime_type: str = "audio/webm"
    filename: str = "utterance.webm"
    correlation_id: str | None = None
    max_allowed_tier: ModelTierLevel = "high"
    preloaded_context: dict[str, Any] | None = None
    permitted_tools: list[dict[str, Any]] | None = None
    synthesize_audio: bool = True
    voice_name: str = "alloy"
    evaluate_speaker_risk: bool = True
    metadata: dict[str, str] = Field(default_factory=dict)

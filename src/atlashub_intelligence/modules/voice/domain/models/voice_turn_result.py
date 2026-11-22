from pydantic import BaseModel

from atlashub_intelligence.modules.agent.domain.models import AgentTurnResult
from atlashub_intelligence.modules.speaker_risk.domain.models import SpeakerRiskAssessment
from atlashub_intelligence.modules.voice.domain.models.transcription_result import (
    TranscriptionResult,
)


class VoiceTurnResult(BaseModel):
    transcript: TranscriptionResult
    agent_turn: AgentTurnResult
    speaker_risk: SpeakerRiskAssessment | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    stt_provider: str
    tts_provider: str | None = None

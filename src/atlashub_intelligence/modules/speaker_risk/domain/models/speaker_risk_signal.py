from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SpeakerRiskOutcome = Literal["NORMAL", "UNCERTAIN", "SUSPICIOUS", "NO_ENROLLMENT"]


class SpeakerRiskAssessment(BaseModel):
    assessment_id: str
    user_id: str
    org_id: str | None = None
    outcome: SpeakerRiskOutcome
    similarity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    liveness_score: float = Field(ge=0.0, le=1.0)
    diarization_speaker_count: int = Field(default=1, ge=0)
    single_speaker_verified: bool = True
    allows_voice_turn: bool = True
    requires_step_up_reauth: bool = False
    fallback_channel: Literal["PASSKEY_OR_MFA_OR_TEXT"] = "PASSKEY_OR_MFA_OR_TEXT"
    reasons: list[str] = Field(default_factory=list)
    raw_audio_retained: bool = False
    evaluated_at: datetime

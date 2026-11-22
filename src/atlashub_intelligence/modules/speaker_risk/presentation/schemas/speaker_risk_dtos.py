from datetime import datetime

from pydantic import BaseModel, Field


class EnrollVoiceProfileRequest(BaseModel):
    samples_base64: list[str] = Field(min_length=1)
    audio_mime_type: str = "audio/webm"
    consent_granted: bool = False
    consent_version: str = "v1"
    step_up_verified: bool = False


class EnrolledProfileResponse(BaseModel):
    profile_id: str
    user_id: str
    org_id: str | None = None
    consent_granted: bool
    consent_version: str
    sample_count: int
    raw_audio_retained: bool = False
    created_at: datetime


class EvaluateSpeakerRiskRequest(BaseModel):
    audio_base64: str = Field(min_length=1)
    audio_mime_type: str = "audio/webm"
    metadata: dict[str, str] = Field(default_factory=dict)

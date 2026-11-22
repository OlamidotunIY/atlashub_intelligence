from datetime import datetime

from pydantic import BaseModel, Field


class EnrolledVoiceProfile(BaseModel):
    profile_id: str
    user_id: str
    org_id: str | None = None
    consent_granted: bool
    consent_version: str
    step_up_verified: bool
    embedding_version: str = "spectral-v1"
    encrypted_embedding_token: str
    sample_count: int = Field(ge=3)
    created_at: datetime
    revoked: bool = False

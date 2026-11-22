import uuid
from datetime import UTC, datetime

from atlashub_intelligence.modules.speaker_risk.domain.models import EnrolledVoiceProfile
from atlashub_intelligence.modules.speaker_risk.domain.policies import SpeakerRiskPolicy
from atlashub_intelligence.modules.speaker_risk.domain.ports import (
    SpeakerSignalExtractorPort,
    VoiceProfileStorePort,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class EnrollVoiceProfileUseCase:
    """Enrolls an encrypted voice risk embedding with explicit consent & step-up auth."""

    def __init__(
        self,
        *,
        store: VoiceProfileStorePort,
        extractor: SpeakerSignalExtractorPort,
        policy: SpeakerRiskPolicy | None = None,
    ) -> None:
        self._store = store
        self._extractor = extractor
        self._policy = policy or SpeakerRiskPolicy()

    async def execute(
        self,
        *,
        principal_context: PrincipalContextClaims,
        audio_samples: list[bytes],
        mime_type: str = "audio/webm",
        consent_granted: bool,
        consent_version: str = "v1",
        step_up_verified: bool,
    ) -> EnrolledVoiceProfile:
        self._policy.assert_enrollment_allowed(
            consent_granted=consent_granted,
            step_up_verified=step_up_verified,
            sample_count=len(audio_samples),
        )

        extracted = [
            await self._extractor.extract(audio_bytes=sample, mime_type=mime_type)
            for sample in audio_samples
        ]
        dims = len(extracted[0].embedding)
        averaged = [
            round(sum(item.embedding[i] for item in extracted) / len(extracted), 6)
            for i in range(dims)
        ]

        encrypted_token = self._store.encrypt_embedding(averaged)
        profile = EnrolledVoiceProfile(
            profile_id=f"vp-{uuid.uuid4().hex[:14]}",
            user_id=principal_context.user_id,
            org_id=principal_context.org_id,
            consent_granted=True,
            consent_version=consent_version,
            step_up_verified=True,
            encrypted_embedding_token=encrypted_token,
            sample_count=len(audio_samples),
            created_at=datetime.now(UTC),
            revoked=False,
        )
        return await self._store.save(profile)

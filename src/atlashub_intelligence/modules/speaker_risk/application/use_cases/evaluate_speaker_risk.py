import math

from atlashub_intelligence.modules.speaker_risk.domain.models import SpeakerRiskAssessment
from atlashub_intelligence.modules.speaker_risk.domain.policies import SpeakerRiskPolicy
from atlashub_intelligence.modules.speaker_risk.domain.ports import (
    SpeakerSignalExtractorPort,
    VoiceProfileStorePort,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class EvaluateSpeakerRiskUseCase:
    """Evaluates liveness, diarization, and optional ASV similarity without replacing MFA."""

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
        audio_bytes: bytes,
        mime_type: str = "audio/webm",
        metadata: dict[str, str] | None = None,
    ) -> SpeakerRiskAssessment:
        signals = await self._extractor.extract(
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            metadata=metadata,
        )
        profile = await self._store.get_active(
            user_id=principal_context.user_id,
            org_id=principal_context.org_id,
        )

        similarity: float | None = None
        if profile is not None and not profile.revoked:
            enrolled_vec = self._store.decrypt_embedding(profile.encrypted_embedding_token)
            similarity = round(max(0.0, min(1.0, _cosine(enrolled_vec, signals.embedding))), 4)

        return self._policy.assess(
            user_id=principal_context.user_id,
            org_id=principal_context.org_id,
            profile=profile,
            similarity_score=similarity,
            liveness_score=signals.liveness_score,
            diarization_speaker_count=signals.diarization_speaker_count,
        )


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)

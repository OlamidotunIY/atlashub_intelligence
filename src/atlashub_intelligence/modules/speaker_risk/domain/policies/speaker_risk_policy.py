import uuid
from datetime import UTC, datetime

from atlashub_intelligence.modules.speaker_risk.domain.models import (
    EnrolledVoiceProfile,
    SpeakerRiskAssessment,
    SpeakerRiskOutcome,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError


class SpeakerRiskPolicy:
    """Evaluates separate liveness, diarization, and ASV signals (never standalone auth)."""

    def __init__(
        self,
        *,
        liveness_reject_threshold: float = 0.45,
        similarity_uncertain_threshold: float = 0.65,
        similarity_suspicious_threshold: float = 0.35,
    ) -> None:
        self._liveness_min = liveness_reject_threshold
        self._sim_uncertain = similarity_uncertain_threshold
        self._sim_suspicious = similarity_suspicious_threshold

    def assert_enrollment_allowed(
        self,
        *,
        consent_granted: bool,
        step_up_verified: bool,
        sample_count: int,
    ) -> None:
        if not consent_granted:
            raise AuthorizationError(
                "Explicit revocable biometric consent is required before voice enrollment."
            )
        if not step_up_verified:
            raise AuthorizationError(
                "Strong step-up authentication (passkey/MFA) is required for voice enrollment."
            )
        if sample_count < 3:
            raise ValueError("Voice profile enrollment requires at least 3 prompted samples.")

    def assess(
        self,
        *,
        user_id: str,
        org_id: str | None,
        profile: EnrolledVoiceProfile | None,
        similarity_score: float | None,
        liveness_score: float,
        diarization_speaker_count: int,
    ) -> SpeakerRiskAssessment:
        reasons: list[str] = []
        single_speaker = diarization_speaker_count <= 1

        if liveness_score < self._liveness_min:
            reasons.append(
                f"Anti-spoof liveness score ({liveness_score:.2f}) fell below "
                f"{self._liveness_min:.2f}; suspected replay or synthetic voice."
            )
            return self._build(
                user_id=user_id,
                org_id=org_id,
                outcome="SUSPICIOUS",
                similarity_score=similarity_score,
                liveness_score=liveness_score,
                diarization_speaker_count=diarization_speaker_count,
                single_speaker=single_speaker,
                allows_voice_turn=False,
                requires_step_up_reauth=True,
                reasons=reasons,
            )

        if profile is None or profile.revoked:
            reasons.append(
                "No active consented voice profile enrolled; continuing with standard session "
                "auth and non-biometric verification."
            )
            return self._build(
                user_id=user_id,
                org_id=org_id,
                outcome="NO_ENROLLMENT",
                similarity_score=None,
                liveness_score=liveness_score,
                diarization_speaker_count=diarization_speaker_count,
                single_speaker=single_speaker,
                allows_voice_turn=True,
                requires_step_up_reauth=False,
                reasons=reasons,
            )

        if diarization_speaker_count > 1:
            reasons.append(
                f"Diarization detected {diarization_speaker_count} speakers in audio clip; "
                "pausing sensitive voice actions until confirmed."
            )
            return self._build(
                user_id=user_id,
                org_id=org_id,
                outcome="UNCERTAIN",
                similarity_score=similarity_score,
                liveness_score=liveness_score,
                diarization_speaker_count=diarization_speaker_count,
                single_speaker=False,
                allows_voice_turn=True,
                requires_step_up_reauth=True,
                reasons=reasons,
            )

        if similarity_score is not None and similarity_score < self._sim_suspicious:
            reasons.append(
                f"Speaker similarity ({similarity_score:.2f}) indicates likely different "
                "speaker; blocking voice action and requiring reauthentication."
            )
            return self._build(
                user_id=user_id,
                org_id=org_id,
                outcome="SUSPICIOUS",
                similarity_score=similarity_score,
                liveness_score=liveness_score,
                diarization_speaker_count=diarization_speaker_count,
                single_speaker=True,
                allows_voice_turn=False,
                requires_step_up_reauth=True,
                reasons=reasons,
            )

        if similarity_score is not None and similarity_score < self._sim_uncertain:
            reasons.append(
                f"Borderline speaker similarity ({similarity_score:.2f}; may reflect cold, "
                "noise, or microphone change); passkey/MFA or text fallback available."
            )
            return self._build(
                user_id=user_id,
                org_id=org_id,
                outcome="UNCERTAIN",
                similarity_score=similarity_score,
                liveness_score=liveness_score,
                diarization_speaker_count=diarization_speaker_count,
                single_speaker=True,
                allows_voice_turn=True,
                requires_step_up_reauth=True,
                reasons=reasons,
            )

        reasons.append("Voice liveness, single-speaker check, and profile risk signal normal.")
        return self._build(
            user_id=user_id,
            org_id=org_id,
            outcome="NORMAL",
            similarity_score=similarity_score,
            liveness_score=liveness_score,
            diarization_speaker_count=diarization_speaker_count,
            single_speaker=True,
            allows_voice_turn=True,
            requires_step_up_reauth=False,
            reasons=reasons,
        )

    @staticmethod
    def _build(
        *,
        user_id: str,
        org_id: str | None,
        outcome: SpeakerRiskOutcome,
        similarity_score: float | None,
        liveness_score: float,
        diarization_speaker_count: int,
        single_speaker: bool,
        allows_voice_turn: bool,
        requires_step_up_reauth: bool,
        reasons: list[str],
    ) -> SpeakerRiskAssessment:
        return SpeakerRiskAssessment(
            assessment_id=f"spk-{uuid.uuid4().hex[:14]}",
            user_id=user_id,
            org_id=org_id,
            outcome=outcome,
            similarity_score=similarity_score,
            liveness_score=liveness_score,
            diarization_speaker_count=diarization_speaker_count,
            single_speaker_verified=single_speaker,
            allows_voice_turn=allows_voice_turn,
            requires_step_up_reauth=requires_step_up_reauth,
            reasons=reasons,
            raw_audio_retained=False,
            evaluated_at=datetime.now(UTC),
        )

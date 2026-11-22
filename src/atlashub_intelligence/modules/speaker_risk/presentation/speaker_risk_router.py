from __future__ import annotations

import base64
import binascii
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request

from atlashub_intelligence.modules.speaker_risk.domain.models import SpeakerRiskAssessment
from atlashub_intelligence.modules.speaker_risk.presentation.schemas import (
    EnrolledProfileResponse,
    EnrollVoiceProfileRequest,
    EvaluateSpeakerRiskRequest,
)
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.domain.models import (
    PrincipalContextClaims,
    ServiceTokenClaims,
)
from atlashub_intelligence.shared.presentation.http.dependencies import (
    require_principal_context,
    verify_service_auth,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

speaker_risk_router = APIRouter(prefix="/speaker-risk", tags=["speaker-risk"])


@speaker_risk_router.post("/enroll", response_model=EnrolledProfileResponse)
async def enroll_voice_profile(
    body: EnrollVoiceProfileRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> EnrolledProfileResponse:
    container: AppContainer = request.app.state.container
    samples = [_decode_b64(item) for item in body.samples_base64]
    profile = await container.enroll_voice_profile.execute(
        principal_context=principal_context,
        audio_samples=samples,
        mime_type=body.audio_mime_type,
        consent_granted=body.consent_granted,
        consent_version=body.consent_version,
        step_up_verified=body.step_up_verified,
    )
    return EnrolledProfileResponse(
        profile_id=profile.profile_id,
        user_id=profile.user_id,
        org_id=profile.org_id,
        consent_granted=profile.consent_granted,
        consent_version=profile.consent_version,
        sample_count=profile.sample_count,
        raw_audio_retained=False,
        created_at=profile.created_at,
    )


@speaker_risk_router.post("/evaluate", response_model=SpeakerRiskAssessment)
async def evaluate_speaker_risk(
    body: EvaluateSpeakerRiskRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> SpeakerRiskAssessment:
    container: AppContainer = request.app.state.container
    audio_bytes = _decode_b64(body.audio_base64)
    return await container.evaluate_speaker_risk.execute(
        principal_context=principal_context,
        audio_bytes=audio_bytes,
        mime_type=body.audio_mime_type,
        metadata=body.metadata,
    )


@speaker_risk_router.delete("/profile")
async def revoke_voice_profile(
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> dict[str, bool]:
    container: AppContainer = request.app.state.container
    deleted = await container.revoke_voice_profile.execute(
        principal_context=principal_context
    )
    return {"revoked": True, "deleted": deleted}


def _decode_b64(raw: str) -> bytes:
    try:
        return base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AtlasIntelligenceError(
            "Invalid base64 audio sample payload.",
            code="INVALID_VOICE_AUDIO",
            status_code=400,
        ) from exc

import asyncio
import base64
import json

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from atlashub_intelligence.main import create_app
from atlashub_intelligence.modules.speaker_risk.application.use_cases import (
    EnrollVoiceProfileUseCase,
    EvaluateSpeakerRiskUseCase,
    RevokeVoiceProfileUseCase,
)
from atlashub_intelligence.modules.speaker_risk.domain.policies import SpeakerRiskPolicy
from atlashub_intelligence.modules.speaker_risk.infrastructure.adapters import (
    DeterministicAcousticSignalExtractor,
)
from atlashub_intelligence.modules.speaker_risk.infrastructure.persistence import (
    InMemoryEncryptedVoiceProfileStore,
)
from atlashub_intelligence.modules.voice.domain.models import VoiceTurnInput
from atlashub_intelligence.modules.voice.domain.policies import VoiceAudioValidator
from atlashub_intelligence.shared.domain.errors import (
    AtlasIntelligenceError,
    AuthorizationError,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import (
    PrincipalContextVerifier,
    ServiceAuthManager,
)


def _claims(*, user_id: str = "user-v1", org_id: str | None = "org-v1") -> PrincipalContextClaims:
    return PrincipalContextClaims(
        user_id=user_id,
        org_id=org_id,
        conversation_id="conv-voice-1",
        payment_environment="LIVE",
        permissions_snapshot=["intelligence:ask", "intelligence:read"],
        billing_tier="PRO",
        iat=1700000000,
        exp=1900000000,
    )


def test_voice_audio_validator_rejects_empty_and_unsupported_mime() -> None:
    validator = VoiceAudioValidator(max_bytes=1024)
    assert validator.validate(audio_bytes=b"1234", mime_type="audio/webm;codecs=opus") == (
        "audio/webm"
    )
    with pytest.raises(AtlasIntelligenceError):
        validator.validate(audio_bytes=b"", mime_type="audio/webm")
    with pytest.raises(AtlasIntelligenceError):
        validator.validate(audio_bytes=b"x" * 2048, mime_type="audio/webm")
    with pytest.raises(AtlasIntelligenceError):
        validator.validate(audio_bytes=b"1234", mime_type="video/mp4")


async def test_speaker_risk_enrollment_encryption_spoof_and_revocation() -> None:
    store = InMemoryEncryptedVoiceProfileStore(encryption_secret="voice-test-secret-32chars-xx")
    extractor = DeterministicAcousticSignalExtractor()
    policy = SpeakerRiskPolicy()
    enroll = EnrollVoiceProfileUseCase(store=store, extractor=extractor, policy=policy)
    evaluate = EvaluateSpeakerRiskUseCase(store=store, extractor=extractor, policy=policy)
    revoke = RevokeVoiceProfileUseCase(store=store)

    claims = _claims()

    # Enrollment requires explicit consent and step-up verification
    with pytest.raises(AuthorizationError):
        await enroll.execute(
            principal_context=claims,
            audio_samples=[b"TEXT:sample one", b"TEXT:sample two", b"TEXT:sample three"],
            consent_granted=False,
            step_up_verified=True,
        )
    with pytest.raises(AuthorizationError):
        await enroll.execute(
            principal_context=claims,
            audio_samples=[b"TEXT:sample one", b"TEXT:sample two", b"TEXT:sample three"],
            consent_granted=True,
            step_up_verified=False,
        )

    genuine_samples = [
        b"genuine-voice-clip-alpha-1234567890",
        b"genuine-voice-clip-alpha-1234567891",
        b"genuine-voice-clip-alpha-1234567892",
    ]
    profile = await enroll.execute(
        principal_context=claims,
        audio_samples=genuine_samples,
        consent_granted=True,
        step_up_verified=True,
    )
    assert profile.encrypted_embedding_token.startswith("gAAAAA")

    # Matching sample produces NORMAL outcome and does not retain raw audio
    normal = await evaluate.execute(
        principal_context=claims,
        audio_bytes=b"genuine-voice-clip-alpha-1234567890",
    )
    assert normal.outcome == "NORMAL"
    assert normal.allows_voice_turn is True
    assert normal.raw_audio_retained is False

    # Replay/spoof audio is flagged SUSPICIOUS with fallback prompt
    spoof = await evaluate.execute(
        principal_context=claims,
        audio_bytes=b"SPOOFED_AUDIO_REPLAY_CLIP_XYZ_12345",
        metadata={"simulated_spoof": "true"},
    )
    assert spoof.outcome == "SUSPICIOUS"
    assert spoof.allows_voice_turn is False
    assert spoof.requires_step_up_reauth is True
    assert spoof.fallback_channel == "PASSKEY_OR_MFA_OR_TEXT"

    # Multi-speaker diarization triggers UNCERTAIN without hard account ban
    multi = await evaluate.execute(
        principal_context=claims,
        audio_bytes=b"genuine-voice-clip-alpha-1234567890",
        metadata={"diarization_speaker_count": "2"},
    )
    assert multi.outcome == "UNCERTAIN"
    assert multi.single_speaker_verified is False
    assert multi.requires_step_up_reauth is True

    # Revoking purges template and returns NO_ENROLLMENT (non-biometric fallback works)
    assert await revoke.execute(principal_context=claims) is True
    no_profile = await evaluate.execute(
        principal_context=claims,
        audio_bytes=b"genuine-voice-clip-alpha-1234567890",
    )
    assert no_profile.outcome == "NO_ENROLLMENT"
    assert no_profile.allows_voice_turn is True


async def test_http_voice_turn_and_speaker_risk_endpoints(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)

    async with app.router.lifespan_context(app):
        peer_settings = test_settings.model_copy(
            update={
                "ai_service_issuer": test_settings.ai_expected_peer_issuer,
                "ai_backend_audience": test_settings.ai_service_audience,
            }
        )
        signer = ServiceAuthManager(peer_settings)
        principal_token = PrincipalContextVerifier(test_settings).mint(
            user_id="user-voice-http",
            org_id="org-voice-http",
            conversation_id="conv-voice-http",
            permissions_snapshot=["intelligence:ask"],
        )

        audio_b64 = base64.b64encode(
            b"TEXT:How is my business health summary looking?"
        ).decode("ascii")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            turn_body = json.dumps(
                {
                    "conversation_id": "conv-voice-http",
                    "audio_base64": audio_b64,
                    "audio_mime_type": "audio/wav",
                    "permitted_tools": [],
                }
            ).encode("utf-8")
            t_headers = signer.sign_outbound_headers(
                method="POST", path="/v1/voice/turn", body=turn_body
            )
            t_headers["X-AtlasHub-Principal-Context"] = principal_token
            t_headers["Content-Type"] = "application/json"

            resp = await client.post("/v1/voice/turn", content=turn_body, headers=t_headers)
            assert resp.status_code == 200
            data = resp.json()
            assert data["transcript"] == "How is my business health summary looking?"
            assert data["stt_provider"] == "mock-stt"
            assert data["tts_provider"] == "local-wav"
            assert data["speaker_risk"]["outcome"] == "NO_ENROLLMENT"
            assert data["speaker_risk"]["raw_audio_retained"] is False

            # Suspected spoofed audio is blocked cleanly even before STT/agent invocation
            spoof_b64 = base64.b64encode(b"SPOOFED_AUDIO_CLONE_PAYLOAD").decode("ascii")
            spoof_body = json.dumps(
                {
                    "conversation_id": "conv-voice-http",
                    "audio_base64": spoof_b64,
                    "audio_mime_type": "audio/wav",
                    "metadata": {"simulated_spoof": "true"},
                }
            ).encode("utf-8")
            s_headers = signer.sign_outbound_headers(
                method="POST", path="/v1/voice/turn", body=spoof_body
            )
            s_headers["X-AtlasHub-Principal-Context"] = principal_token
            s_headers["Content-Type"] = "application/json"
            s_resp = await client.post("/v1/voice/turn", content=spoof_body, headers=s_headers)
            assert s_resp.status_code == 403


def test_websocket_voice_stream_and_barge_in(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)
    principal_token = PrincipalContextVerifier(test_settings).mint(
        user_id="user-ws-1",
        org_id="org-ws-1",
        conversation_id="conv-ws-1",
        permissions_snapshot=["intelligence:ask"],
    )

    with (
        TestClient(app) as client,
        client.websocket_connect(
            "/v1/voice/stream",
            headers={"X-AtlasHub-Principal-Context": principal_token},
        ) as ws,
    ):
        ws.send_json({"type": "barge_in"})
        ack = ws.receive_json()
        assert ack["event"] == "status"
        assert ack["data"]["phase"] == "barge_in_ack"

        chunk_b64 = base64.b64encode(b"TEXT:What is AtlasHub?").decode("ascii")
        ws.send_json({"type": "audio_chunk", "audio_base64": chunk_b64})
        ws.send_json(
            {"type": "commit", "audio_mime_type": "audio/wav", "synthesize_audio": True}
        )

        events: list[str] = []
        while True:
            msg = ws.receive_json()
            events.append(msg["event"])
            if msg["event"] in {"done", "error"}:
                break

        assert "speaker_risk" in events
        assert "transcript" in events
        assert "audio_chunk" in events
        assert events[-1] == "done"


async def test_stream_voice_session_barge_in_cancellation(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)
    async with app.router.lifespan_context(app):
        container = app.state.container
        barge_in = asyncio.Event()
        barge_in.set()

        events = [
            ev
            async for ev in container.stream_voice_session.process_utterance(
                VoiceTurnInput(
                    conversation_id="conv-barge-1",
                    audio_bytes=b"TEXT:Hello AtlasHub",
                    audio_mime_type="audio/wav",
                    principal_context=_claims(),
                ),
                barge_in_event=barge_in,
            )
        ]
        assert any(
            ev.event == "status" and ev.data.get("phase") == "interrupted_by_barge_in"
            for ev in events
        )

import time

import jwt
import pytest

from atlashub_intelligence.shared.domain.errors import (
    AuthenticationError,
    AuthorizationError,
    ReplayDetectedError,
)
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import (
    PrincipalContextVerifier,
    ServiceAuthManager,
)


async def test_service_auth_round_trip_and_replay_rejection(test_settings: Settings) -> None:
    manager = ServiceAuthManager(test_settings)
    body = b'{"question":"How is revenue?"}'
    headers = manager.sign_outbound_headers(
        method="POST",
        path="/v1/agent/turn",
        body=body,
        correlation_id="corr-1",
    )

    # Swap issuer/audience expectations to simulate inbound from Java peer
    inbound_settings = test_settings.model_copy(
        update={
            "ai_expected_peer_issuer": test_settings.ai_service_issuer,
            "ai_service_audience": test_settings.ai_backend_audience,
        }
    )
    verifier = ServiceAuthManager(inbound_settings)
    claims = await verifier.verify_inbound_request(
        headers=headers,
        method="POST",
        path="/v1/agent/turn",
        body=body,
    )
    assert claims.iss == "atlashub-intelligence"

    with pytest.raises(ReplayDetectedError):
        await verifier.verify_inbound_request(
            headers=headers,
            method="POST",
            path="/v1/agent/turn",
            body=body,
        )


async def test_service_auth_rejects_tampered_hmac(test_settings: Settings) -> None:
    manager = ServiceAuthManager(test_settings)
    headers = manager.sign_outbound_headers(method="GET", path="/v1/metrics")
    headers["X-AtlasHub-Signature"] = "0" * 64

    inbound_settings = test_settings.model_copy(
        update={
            "ai_expected_peer_issuer": test_settings.ai_service_issuer,
            "ai_service_audience": test_settings.ai_backend_audience,
        }
    )
    verifier = ServiceAuthManager(inbound_settings)
    with pytest.raises(AuthenticationError, match="HMAC signature mismatch"):
        await verifier.verify_inbound_request(
            headers=headers,
            method="GET",
            path="/v1/metrics",
            body=b"",
        )


def test_principal_context_allows_nullable_org_and_explicit_payment_env(
    test_settings: Settings,
) -> None:
    verifier = PrincipalContextVerifier(test_settings)

    zero_org_token = verifier.mint(
        user_id="usr_123",
        org_id=None,
        conversation_id="conv_1",
        payment_environment=None,
    )
    zero_org_claims = verifier.verify(zero_org_token)
    assert zero_org_claims.user_id == "usr_123"
    assert zero_org_claims.org_id is None
    assert zero_org_claims.payment_environment is None

    org_token = verifier.mint(
        user_id="usr_123",
        org_id="org_456",
        conversation_id="conv_2",
        payment_environment="TEST",
        permissions_snapshot=["intelligence:ask", "intelligence:read"],
    )
    org_claims = verifier.verify(org_token)
    assert org_claims.org_id == "org_456"
    assert org_claims.payment_environment == "TEST"
    assert "intelligence:ask" in org_claims.permissions_snapshot


def test_principal_context_rejects_expired_token(test_settings: Settings) -> None:
    verifier = PrincipalContextVerifier(test_settings)
    now = int(time.time())
    expired_token = jwt.encode(
        {
            "iss": test_settings.ai_expected_peer_issuer,
            "aud": test_settings.ai_service_audience,
            "user_id": "usr_123",
            "conversation_id": "conv_1",
            "iat": now - 120,
            "exp": now - 60,
        },
        test_settings.ai_principal_context_secret.get_secret_value(),
        algorithm="HS256",
    )
    with pytest.raises(AuthorizationError, match="Invalid delegated principal context"):
        verifier.verify(expired_token)

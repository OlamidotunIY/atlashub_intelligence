import time
from typing import Literal

import jwt

from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.infrastructure.config import Settings


class PrincipalContextVerifier:
    """Verifies short-lived signed delegated principal context tokens minted by Java backend."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def verify(self, token: str) -> PrincipalContextClaims:
        if not token or not token.strip():
            raise AuthorizationError("Missing X-AtlasHub-Principal-Context header.")

        try:
            decoded = jwt.decode(
                token,
                self._settings.ai_principal_context_secret.get_secret_value(),
                algorithms=["HS256"],
                audience=self._settings.ai_service_audience,
                issuer=self._settings.ai_expected_peer_issuer,
                options={"require": ["user_id", "conversation_id", "iat", "exp"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthorizationError(f"Invalid delegated principal context token: {exc}") from exc

        return PrincipalContextClaims.model_validate(decoded)

    def mint(
        self,
        *,
        user_id: str,
        org_id: str | None = None,
        conversation_id: str,
        session_id: str | None = None,
        correlation_id: str | None = None,
        payment_environment: Literal["TEST", "LIVE"] | None = None,
        permissions_snapshot: list[str] | None = None,
        billing_tier: str = "PRO",
        ttl_seconds: int = 120,
        issuer: str | None = None,
    ) -> str:
        """Helper for tests and local harnesses mimicking Java backend context token minting."""
        now = int(time.time())
        payload = {
            "iss": issuer or self._settings.ai_expected_peer_issuer,
            "aud": self._settings.ai_service_audience,
            "user_id": user_id,
            "org_id": org_id,
            "conversation_id": conversation_id,
            "session_id": session_id,
            "correlation_id": correlation_id,
            "payment_environment": payment_environment,
            "permissions_snapshot": permissions_snapshot or [],
            "billing_tier": billing_tier,
            "iat": now,
            "exp": now + ttl_seconds,
        }
        return jwt.encode(
            payload,
            self._settings.ai_principal_context_secret.get_secret_value(),
            algorithm="HS256",
        )

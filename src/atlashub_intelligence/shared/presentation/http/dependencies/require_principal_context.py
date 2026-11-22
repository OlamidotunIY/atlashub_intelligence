from fastapi import Request

from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.infrastructure.security import PrincipalContextVerifier


async def require_principal_context(request: Request) -> PrincipalContextClaims:
    """Validate and extract the Java-signed delegated principal context token."""
    verifier: PrincipalContextVerifier = request.app.state.container.principal_context_verifier
    raw_token = request.headers.get("x-atlashub-principal-context", "")
    return verifier.verify(raw_token)

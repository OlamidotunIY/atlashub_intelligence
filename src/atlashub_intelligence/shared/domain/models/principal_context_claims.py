from typing import Literal

from pydantic import BaseModel, Field


class PrincipalContextClaims(BaseModel):
    """Authoritative user & optional organization context minted exclusively by Java backend."""

    user_id: str = Field(min_length=1)
    org_id: str | None = None
    conversation_id: str = Field(min_length=1)
    session_id: str | None = None
    correlation_id: str | None = None
    payment_environment: Literal["TEST", "LIVE"] | None = None
    permissions_snapshot: list[str] = Field(default_factory=list)
    billing_tier: str = "unknown"
    iat: int
    exp: int

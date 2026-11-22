from typing import Any

from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class ExternalServiceError(AtlasIntelligenceError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 502,
        code: str = "BACKEND_GATEWAY_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code, details=details)

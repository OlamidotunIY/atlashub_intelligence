from typing import Any

from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class ProviderTimeoutError(AtlasIntelligenceError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="LLM_PROVIDER_TIMEOUT",
            status_code=504,
            details=details,
        )

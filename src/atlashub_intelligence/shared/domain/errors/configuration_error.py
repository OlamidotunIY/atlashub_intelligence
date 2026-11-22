from typing import Any

from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class ConfigurationError(AtlasIntelligenceError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="CONFIGURATION_ERROR",
            status_code=500,
            details=details,
        )

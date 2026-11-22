from typing import Any


class AtlasIntelligenceError(Exception):
    """Base structured error for AtlasHub Intelligence."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "ATLASHUB_INTELLIGENCE_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}

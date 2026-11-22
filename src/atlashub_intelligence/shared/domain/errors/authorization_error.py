from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class AuthorizationError(AtlasIntelligenceError):
    def __init__(self, message: str = "Forbidden", code: str = "FORBIDDEN") -> None:
        super().__init__(message, code=code, status_code=403)

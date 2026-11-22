from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class AuthenticationError(AtlasIntelligenceError):
    def __init__(
        self,
        message: str = "Authentication failed",
        code: str = "UNAUTHORIZED",
    ) -> None:
        super().__init__(message, code=code, status_code=401)

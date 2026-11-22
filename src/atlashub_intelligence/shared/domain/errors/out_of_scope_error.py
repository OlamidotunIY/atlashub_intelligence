from atlashub_intelligence.shared.domain.errors.base_error import AtlasIntelligenceError


class OutOfScopeError(AtlasIntelligenceError):
    def __init__(
        self,
        message: str = (
            "I am Atlas Intelligence, AtlasHub's business assistant. I can help with "
            "commerce, inventory, payments, accounting, financing insights, "
            "and organization workflows."
        ),
    ) -> None:
        super().__init__(message, code="OUT_OF_SCOPE", status_code=200)

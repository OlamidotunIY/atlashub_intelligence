from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.infrastructure.logging import get_correlation_id


def register_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(AtlasIntelligenceError)
    async def handle_atlas_intelligence_error(
        _request: Request, exc: AtlasIntelligenceError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "correlationId": get_correlation_id(),
                    "details": exc.details,
                }
            },
        )

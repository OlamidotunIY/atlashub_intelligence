from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from fastapi import APIRouter, Request

from atlashub_intelligence.shared.presentation.http.schemas import (
    DependencyHealth,
    HealthResponse,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    container: AppContainer = request.app.state.container
    settings = container.settings
    llm_router = container.llm_router
    backend_client = container.backend_client
    redis_client = container.redis_client

    configured_providers = llm_router.configured_provider_names()
    llm_ok = await llm_router.health_check()

    dependencies: dict[str, DependencyHealth] = {
        "llm": DependencyHealth(
            status="ok" if llm_ok else "unavailable",
            detail=",".join(configured_providers) if configured_providers else "no provider keys",
        ),
        "atlashub_backend": DependencyHealth(
            status="ok" if await backend_client.ping_health() else "degraded",
        ),
        "knowledge_store": DependencyHealth(
            status="ok",
            detail=container.knowledge_store.index_name,
        ),
    }

    if redis_client is not None:
        try:
            await redis_client.ping()
            dependencies["redis"] = DependencyHealth(status="ok")
        except Exception as exc:
            dependencies["redis"] = DependencyHealth(status="degraded", detail=str(exc))
    else:
        dependencies["redis"] = DependencyHealth(status="not_configured")

    overall_status: Literal["ok", "degraded"] = "ok" if llm_ok else "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        environment=settings.app_env,
        configured_llm_providers=configured_providers,
        dependencies=dependencies,
    )

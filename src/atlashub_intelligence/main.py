from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from elasticsearch import AsyncElasticsearch
from fastapi import APIRouter, FastAPI
from redis.asyncio import Redis

from atlashub_intelligence.container import AppContainer
from atlashub_intelligence.modules.actions.presentation import actions_router
from atlashub_intelligence.modules.agent.presentation import agent_router
from atlashub_intelligence.modules.forecasting.presentation import forecasting_router
from atlashub_intelligence.modules.knowledge.infrastructure.elasticsearch import (
    ElasticsearchKnowledgeStore,
)
from atlashub_intelligence.modules.knowledge.infrastructure.seed import seed_verified_knowledge
from atlashub_intelligence.modules.knowledge.presentation import knowledge_router
from atlashub_intelligence.modules.speaker_risk.presentation import speaker_risk_router
from atlashub_intelligence.modules.voice.presentation import voice_router
from atlashub_intelligence.shared.infrastructure.config import Settings, get_settings
from atlashub_intelligence.shared.infrastructure.logging import configure_logging, get_logger
from atlashub_intelligence.shared.infrastructure.security import RedisReplayStore
from atlashub_intelligence.shared.presentation.http import (
    health_router,
    metrics_router,
    register_correlation_middleware,
    register_exception_handlers,
)

logger = get_logger("app")


def create_app(settings: Settings | None = None, *, connect_infra: bool = True) -> FastAPI:
    """Create and configure the AtlasHub Intelligence FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, json_logs=cfg.log_json)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        container = AppContainer.build(cfg)
        application.state.container = container

        if connect_infra and cfg.app_env != "test":
            try:
                redis_client: Redis = Redis.from_url(cfg.redis_url, decode_responses=True)
                await redis_client.ping()
                container.redis_client = redis_client
                container.service_auth.set_replay_store(RedisReplayStore(redis_client))
            except Exception as exc:
                logger.warning("redis_startup_unavailable", error=str(exc))

            try:
                es_kwargs: dict[str, object] = {"hosts": [cfg.elasticsearch_url]}
                if cfg.elasticsearch_api_key is not None:
                    es_kwargs["api_key"] = cfg.elasticsearch_api_key.get_secret_value()
                es_client = AsyncElasticsearch(**es_kwargs)  # type: ignore[arg-type]
                if await es_client.ping():
                    container.es_client = es_client
                    container.swap_knowledge_store(
                        ElasticsearchKnowledgeStore(client=es_client)
                    )
                else:
                    await es_client.close()
            except Exception as exc:
                logger.warning("elasticsearch_startup_unavailable", error=str(exc))

        try:
            await seed_verified_knowledge(container.ingest_knowledge_document)
        except Exception as exc:
            logger.warning("knowledge_seed_skipped", error=str(exc))

        try:
            yield
        finally:
            await container.backend_client.aclose()
            if container.redis_client is not None:
                await container.redis_client.aclose()
            if container.es_client is not None:
                await container.es_client.close()

    application = FastAPI(
        title="AtlasHub Intelligence Service",
        version="0.1.0",
        description=(
            "Business Intelligence, LangGraph Orchestration & Voice AI Service for AtlasHub"
        ),
        lifespan=lifespan,
    )

    register_correlation_middleware(application)
    register_exception_handlers(application)

    v1_router = APIRouter(prefix="/v1")
    v1_router.include_router(health_router)
    v1_router.include_router(metrics_router)
    v1_router.include_router(agent_router)
    v1_router.include_router(knowledge_router)
    v1_router.include_router(actions_router)
    v1_router.include_router(forecasting_router)
    v1_router.include_router(speaker_risk_router)
    v1_router.include_router(voice_router)
    application.include_router(v1_router)
    return application


app = create_app()

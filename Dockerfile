# ==============================================================================
# AtlasHub Intelligence Service - Production Dockerfile (Python 3.12 + uv)
# ==============================================================================

FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.10.9 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY config ./config
RUN uv sync --frozen --no-dev

# ── Runner ────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runner

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 python \
    && useradd --system --uid 1001 --gid python atlashub

WORKDIR /app

COPY --from=builder --chown=atlashub:python /app/.venv /app/.venv
COPY --from=builder --chown=atlashub:python /app/src /app/src
COPY --from=builder --chown=atlashub:python /app/config /app/config
COPY --from=builder --chown=atlashub:python /app/pyproject.toml /app/pyproject.toml

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    PYTHONUNBUFFERED=1 \
    APP_PORT=8001 \
    MODEL_REGISTRY_PATH="/app/config/model_tiers.json"

USER atlashub

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=15s \
  CMD curl -fsS http://localhost:8001/v1/health || exit 1

CMD ["uvicorn", "atlashub_intelligence.main:app", "--host", "0.0.0.0", "--port", "8001"]

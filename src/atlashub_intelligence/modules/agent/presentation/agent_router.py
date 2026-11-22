from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from atlashub_intelligence.modules.agent.domain.models import AgentTurnInput
from atlashub_intelligence.modules.agent.presentation.schemas import (
    AgentTurnRequest,
    AgentTurnResponse,
)
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.domain.models import (
    PrincipalContextClaims,
    ServiceTokenClaims,
)
from atlashub_intelligence.shared.presentation.http.dependencies import (
    require_principal_context,
    verify_service_auth,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/turn", response_model=AgentTurnResponse)
async def run_agent_turn(
    body: AgentTurnRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> AgentTurnResponse:
    container: AppContainer = request.app.state.container
    correlation_id = body.correlation_id or getattr(request.state, "correlation_id", None)
    turn_input = _to_turn_input(
        body=body,
        request=request,
        principal_context=principal_context,
        correlation_id=correlation_id,
    )
    result = await container.run_agent_turn.execute(turn_input)
    container.metrics.record_turn(
        latency_ms=float(result.latency_ms),
        total_tokens=result.usage.total_tokens,
        estimated_cost_usd=result.usage.estimated_cost_usd,
        out_of_scope=result.out_of_scope,
        org_id=principal_context.org_id,
        correlation_id=result.correlation_id,
    )
    return AgentTurnResponse.from_domain(result)


@router.post("/turn/stream")
async def stream_agent_turn(
    body: AgentTurnRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> StreamingResponse:
    container: AppContainer = request.app.state.container
    correlation_id = body.correlation_id or getattr(request.state, "correlation_id", None)
    turn_input = _to_turn_input(
        body=body,
        request=request,
        principal_context=principal_context,
        correlation_id=correlation_id,
    )

    async def event_stream() -> AsyncIterator[str]:
        try:
            async for event in container.stream_agent_turn.execute(turn_input):
                if event.event == "done":
                    usage = event.data.get("usage", {})
                    container.metrics.record_turn(
                        latency_ms=float(event.data.get("latency_ms", 0)),
                        total_tokens=int(usage.get("total_tokens", 0)),
                        estimated_cost_usd=float(usage.get("estimated_cost_usd", 0.0)),
                        out_of_scope=bool(event.data.get("out_of_scope", False)),
                        org_id=principal_context.org_id,
                        correlation_id=event.data.get("correlation_id"),
                    )
                yield (
                    f"event: {event.event}\n"
                    f"data: {json.dumps(event.data, default=str)}\n\n"
                )
        except AtlasIntelligenceError as exc:
            err_payload = {"code": exc.code, "message": exc.message}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def _to_turn_input(
    *,
    body: AgentTurnRequest,
    request: Request,
    principal_context: PrincipalContextClaims,
    correlation_id: str | None,
) -> AgentTurnInput:
    raw_token = request.headers.get("x-atlashub-principal-context")
    return AgentTurnInput(
        conversation_id=body.conversation_id or principal_context.conversation_id,
        message=body.message,
        input_mode=body.input_mode,
        principal_context=principal_context,
        raw_principal_context_token=raw_token,
        correlation_id=correlation_id or principal_context.correlation_id,
        max_allowed_tier=body.max_allowed_tier,
        preloaded_context=body.preloaded_context,
        permitted_tools=body.permitted_tools,
        metadata=body.metadata,
    )

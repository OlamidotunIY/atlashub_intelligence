from __future__ import annotations

import asyncio
import base64
import binascii
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect

from atlashub_intelligence.modules.agent.presentation.schemas import (
    CitationDto,
    EvidenceReferenceDto,
    ProposalSummaryDto,
    ToolExecutionSummaryDto,
    UsageSummaryDto,
)
from atlashub_intelligence.modules.voice.domain.models import VoiceTurnInput
from atlashub_intelligence.modules.voice.presentation.schemas import (
    VoiceTurnRequest,
    VoiceTurnResponse,
)
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.presentation.http.dependencies import (
    require_principal_context,
    verify_service_auth,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

voice_router = APIRouter(prefix="/voice", tags=["voice"])


@voice_router.post(
    "/turn",
    response_model=VoiceTurnResponse,
    dependencies=[Depends(verify_service_auth)],
)
async def run_voice_turn(
    request: Request,
    payload: VoiceTurnRequest,
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> VoiceTurnResponse:
    try:
        audio_bytes = base64.b64decode(payload.audio_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AtlasIntelligenceError(
            "Invalid base64 audio payload.",
            code="INVALID_VOICE_AUDIO",
            status_code=400,
        ) from exc

    container: AppContainer = request.app.state.container
    raw_token = request.headers.get("x-atlashub-principal-context")
    correlation_id = payload.correlation_id or getattr(request.state, "correlation_id", None)

    result = await container.run_voice_turn.execute(
        VoiceTurnInput(
            conversation_id=payload.conversation_id or principal_context.conversation_id,
            audio_bytes=audio_bytes,
            audio_mime_type=payload.audio_mime_type,
            filename=payload.filename,
            principal_context=principal_context,
            raw_principal_context_token=raw_token,
            correlation_id=correlation_id or principal_context.correlation_id,
            max_allowed_tier=payload.max_allowed_tier,
            preloaded_context=payload.preloaded_context,
            permitted_tools=payload.permitted_tools,
            synthesize_audio=payload.synthesize_audio,
            voice_name=payload.voice_name,
            evaluate_speaker_risk=payload.evaluate_speaker_risk,
            metadata=payload.metadata,
        )
    )
    turn = result.agent_turn
    container.metrics.record_turn(
        latency_ms=float(turn.latency_ms),
        total_tokens=turn.usage.total_tokens,
        estimated_cost_usd=turn.usage.estimated_cost_usd,
        out_of_scope=turn.out_of_scope,
        org_id=principal_context.org_id,
        correlation_id=turn.correlation_id,
    )
    return VoiceTurnResponse(
        conversation_id=turn.conversation_id,
        transcript=result.transcript.text,
        stt_provider=result.stt_provider,
        assistant_message=turn.assistant_message,
        speaker_risk=result.speaker_risk,
        citations=[CitationDto.model_validate(c.model_dump()) for c in turn.citations],
        evidence_references=[
            EvidenceReferenceDto.model_validate(e.model_dump())
            for e in turn.evidence_references
        ],
        proposals_created=[
            ProposalSummaryDto.model_validate(p.model_dump())
            for p in turn.proposals_created
        ],
        tool_executions_summary=[
            ToolExecutionSummaryDto.model_validate(t.model_dump())
            for t in turn.tool_executions_summary
        ],
        audio_base64=result.audio_base64,
        audio_mime_type=result.audio_mime_type,
        tts_provider=result.tts_provider,
        usage=UsageSummaryDto.model_validate(turn.usage.model_dump()),
        latency_ms=turn.latency_ms,
        provider=turn.provider,
        model=turn.model,
        finish_reason=turn.finish_reason,
        out_of_scope=turn.out_of_scope,
        summary_update=turn.summary_update,
        correlation_id=turn.correlation_id,
    )


@voice_router.websocket("/stream")
async def stream_voice_websocket(websocket: WebSocket) -> None:
    """Real-time WebSocket voice gateway with VAD commit, speaker-risk signal, and barge-in."""
    container: AppContainer = websocket.app.state.container
    raw_token = websocket.headers.get("x-atlashub-principal-context") or ""
    if not raw_token:
        await websocket.close(code=4401, reason="Missing X-AtlasHub-Principal-Context.")
        return
    try:
        principal_context = container.principal_context_verifier.verify(raw_token)
    except Exception:
        await websocket.close(code=4401, reason="Invalid delegated principal context token.")
        return

    await websocket.accept()
    audio_chunks: list[bytes] = []
    barge_in = asyncio.Event()

    try:
        while True:
            frame = await websocket.receive_json()
            frame_type = str(frame.get("type") or "")

            if frame_type == "barge_in":
                barge_in.set()
                audio_chunks.clear()
                await websocket.send_json({"event": "status", "data": {"phase": "barge_in_ack"}})
                continue

            if frame_type == "audio_chunk":
                raw_b64 = str(frame.get("audio_base64") or "")
                if raw_b64:
                    audio_chunks.append(base64.b64decode(raw_b64))
                continue

            if frame_type == "commit":
                barge_in.clear()
                combined_audio = b"".join(audio_chunks)
                audio_chunks.clear()
                raw_meta = frame.get("metadata")
                meta_dict = (
                    {str(k): str(v) for k, v in raw_meta.items()}
                    if isinstance(raw_meta, dict)
                    else {}
                )
                voice_input = VoiceTurnInput(
                    conversation_id=principal_context.conversation_id,
                    audio_bytes=combined_audio,
                    audio_mime_type=str(frame.get("audio_mime_type") or "audio/webm"),
                    principal_context=principal_context,
                    raw_principal_context_token=raw_token,
                    synthesize_audio=bool(frame.get("synthesize_audio", True)),
                    voice_name=str(frame.get("voice_name") or "alloy"),
                    evaluate_speaker_risk=bool(frame.get("evaluate_speaker_risk", True)),
                    metadata=meta_dict,
                )
                async for ev in container.stream_voice_session.process_utterance(
                    voice_input,
                    barge_in_event=barge_in,
                ):
                    await websocket.send_json({"event": ev.event, "data": ev.data})
    except WebSocketDisconnect:
        barge_in.set()

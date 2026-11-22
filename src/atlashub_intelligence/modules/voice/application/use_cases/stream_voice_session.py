import asyncio
import base64
from collections.abc import AsyncIterator

from atlashub_intelligence.modules.agent.application.use_cases import StreamAgentTurnUseCase
from atlashub_intelligence.modules.agent.domain.models import AgentTurnInput
from atlashub_intelligence.modules.speaker_risk.application.use_cases import (
    EvaluateSpeakerRiskUseCase,
)
from atlashub_intelligence.modules.voice.domain.models import VoiceStreamEvent, VoiceTurnInput
from atlashub_intelligence.modules.voice.domain.policies import VoiceAudioValidator
from atlashub_intelligence.modules.voice.domain.ports import SpeechToTextPort, TextToSpeechPort
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError


class StreamVoiceSessionUseCase:
    """Real-time WebSocket voice streaming with VAD commit, speaker-risk signal, and barge-in."""

    def __init__(
        self,
        *,
        stt_provider: SpeechToTextPort,
        tts_provider: TextToSpeechPort,
        stream_agent_turn: StreamAgentTurnUseCase,
        speaker_risk_evaluator: EvaluateSpeakerRiskUseCase | None = None,
        audio_validator: VoiceAudioValidator | None = None,
    ) -> None:
        self._stt = stt_provider
        self._tts = tts_provider
        self._stream_agent = stream_agent_turn
        self._speaker_risk = speaker_risk_evaluator
        self._validator = audio_validator or VoiceAudioValidator()

    async def process_utterance(
        self,
        voice_input: VoiceTurnInput,
        *,
        barge_in_event: asyncio.Event | None = None,
    ) -> AsyncIterator[VoiceStreamEvent]:
        mime = self._validator.validate(
            audio_bytes=voice_input.audio_bytes,
            mime_type=voice_input.audio_mime_type,
        )

        if voice_input.evaluate_speaker_risk and self._speaker_risk is not None:
            assessment = await self._speaker_risk.execute(
                principal_context=voice_input.principal_context,
                audio_bytes=voice_input.audio_bytes,
                mime_type=mime,
                metadata=voice_input.metadata,
            )
            yield VoiceStreamEvent(
                event="speaker_risk",
                data=assessment.model_dump(mode="json"),
            )
            if not assessment.allows_voice_turn:
                yield VoiceStreamEvent(
                    event="error",
                    data={
                        "code": "SPEAKER_RISK_BLOCKED",
                        "message": (
                            "Voice turn paused due to suspected spoofing or speaker mismatch. "
                            "Use passkey/MFA or text input."
                        ),
                    },
                )
                return

        transcript = await self._stt.transcribe(
            audio_bytes=voice_input.audio_bytes,
            mime_type=mime,
            filename=voice_input.filename,
        )
        if not transcript.text.strip():
            raise AtlasIntelligenceError(
                "Speech transcription returned empty text.",
                code="EMPTY_TRANSCRIPT",
                status_code=400,
            )

        yield VoiceStreamEvent(
            event="transcript",
            data={
                "text": transcript.text,
                "provider": transcript.provider,
                "model": transcript.model,
            },
        )

        agent_input = AgentTurnInput(
            conversation_id=voice_input.conversation_id,
            message=transcript.text,
            input_mode="voice",
            principal_context=voice_input.principal_context,
            raw_principal_context_token=voice_input.raw_principal_context_token,
            correlation_id=voice_input.correlation_id,
            max_allowed_tier=voice_input.max_allowed_tier,
            preloaded_context=voice_input.preloaded_context,
            permitted_tools=voice_input.permitted_tools,
            metadata=dict(voice_input.metadata),
        )

        async for ev in self._stream_agent.execute(agent_input):
            if barge_in_event is not None and barge_in_event.is_set():
                yield VoiceStreamEvent(
                    event="status",
                    data={"phase": "interrupted_by_barge_in"},
                )
                return

            if ev.event == "done":
                final_text = str(ev.data.get("assistant_message") or "")
                if voice_input.synthesize_audio and final_text.strip():
                    synth = await self._tts.synthesize(
                        text=final_text,
                        voice_name=voice_input.voice_name,
                    )
                    if barge_in_event is not None and barge_in_event.is_set():
                        yield VoiceStreamEvent(
                            event="status",
                            data={"phase": "interrupted_by_barge_in"},
                        )
                        return
                    yield VoiceStreamEvent(
                        event="audio_chunk",
                        data={
                            "audio_base64": base64.b64encode(synth.audio_bytes).decode("ascii"),
                            "mime_type": synth.mime_type,
                            "provider": synth.provider,
                        },
                    )
                yield VoiceStreamEvent(event="done", data=ev.data)
            elif ev.event in {"delta", "tool", "proposal", "status"}:
                yield VoiceStreamEvent(event=ev.event, data=ev.data)

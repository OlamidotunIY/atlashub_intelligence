import base64

from atlashub_intelligence.modules.agent.application.use_cases import RunAgentTurnUseCase
from atlashub_intelligence.modules.agent.domain.models import AgentTurnInput
from atlashub_intelligence.modules.speaker_risk.application.use_cases import (
    EvaluateSpeakerRiskUseCase,
)
from atlashub_intelligence.modules.speaker_risk.domain.models import SpeakerRiskAssessment
from atlashub_intelligence.modules.voice.domain.models import VoiceTurnInput, VoiceTurnResult
from atlashub_intelligence.modules.voice.domain.policies import VoiceAudioValidator
from atlashub_intelligence.modules.voice.domain.ports import SpeechToTextPort, TextToSpeechPort
from atlashub_intelligence.shared.domain.errors import (
    AtlasIntelligenceError,
    AuthorizationError,
)


class RunVoiceTurnUseCase:
    """Turn-based voice pipeline (Audio check -> Speaker-risk signal -> STT -> LangGraph -> TTS)."""

    def __init__(
        self,
        *,
        stt_provider: SpeechToTextPort,
        tts_provider: TextToSpeechPort,
        run_agent_turn: RunAgentTurnUseCase,
        speaker_risk_evaluator: EvaluateSpeakerRiskUseCase | None = None,
        audio_validator: VoiceAudioValidator | None = None,
    ) -> None:
        self._stt = stt_provider
        self._tts = tts_provider
        self._agent = run_agent_turn
        self._speaker_risk = speaker_risk_evaluator
        self._validator = audio_validator or VoiceAudioValidator()

    async def execute(self, voice_input: VoiceTurnInput) -> VoiceTurnResult:
        mime = self._validator.validate(
            audio_bytes=voice_input.audio_bytes,
            mime_type=voice_input.audio_mime_type,
        )

        assessment: SpeakerRiskAssessment | None = None
        if voice_input.evaluate_speaker_risk and self._speaker_risk is not None:
            assessment = await self._speaker_risk.execute(
                principal_context=voice_input.principal_context,
                audio_bytes=voice_input.audio_bytes,
                mime_type=mime,
                metadata=voice_input.metadata,
            )
            if not assessment.allows_voice_turn:
                raise AuthorizationError(
                    "Voice action blocked due to elevated speaker/liveness risk. "
                    "Please authenticate with passkey/MFA or switch to text mode."
                )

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

        merged_meta: dict[str, object] = dict(voice_input.metadata)
        if assessment is not None:
            merged_meta["speaker_risk_outcome"] = assessment.outcome

        agent_turn = await self._agent.execute(
            AgentTurnInput(
                conversation_id=voice_input.conversation_id,
                message=transcript.text,
                input_mode="voice",
                principal_context=voice_input.principal_context,
                raw_principal_context_token=voice_input.raw_principal_context_token,
                correlation_id=voice_input.correlation_id,
                max_allowed_tier=voice_input.max_allowed_tier,
                preloaded_context=voice_input.preloaded_context,
                permitted_tools=voice_input.permitted_tools,
                metadata=merged_meta,
            )
        )

        audio_b64: str | None = None
        audio_mime: str | None = None
        tts_provider_name: str | None = None
        if voice_input.synthesize_audio and agent_turn.assistant_message.strip():
            synth = await self._tts.synthesize(
                text=agent_turn.assistant_message,
                voice_name=voice_input.voice_name,
            )
            audio_b64 = base64.b64encode(synth.audio_bytes).decode("ascii")
            audio_mime = synth.mime_type
            tts_provider_name = synth.provider

        return VoiceTurnResult(
            transcript=transcript,
            agent_turn=agent_turn,
            speaker_risk=assessment,
            audio_base64=audio_b64,
            audio_mime_type=audio_mime,
            stt_provider=transcript.provider,
            tts_provider=tts_provider_name,
        )

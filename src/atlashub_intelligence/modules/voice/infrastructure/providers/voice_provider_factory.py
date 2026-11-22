from atlashub_intelligence.modules.voice.domain.ports import SpeechToTextPort, TextToSpeechPort
from atlashub_intelligence.shared.infrastructure.config import Settings

from .groq_whisper_stt_adapter import GroqWhisperSttAdapter
from .mock_stt_adapter import InMemoryMockSttAdapter
from .openai_stt_adapter import OpenAiSttAdapter
from .openai_tts_adapter import OpenAiTtsAdapter
from .silent_wav_tts_adapter import SilentWavTtsAdapter


def build_stt_provider(settings: Settings) -> SpeechToTextPort:
    if settings.groq_api_key:
        return GroqWhisperSttAdapter(
            api_key=settings.groq_api_key.get_secret_value(),
            timeout_seconds=settings.groq_timeout_seconds,
        )
    if settings.allow_paid_models and settings.openai_api_key:
        return OpenAiSttAdapter(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout_seconds=settings.openai_timeout_seconds,
        )
    return InMemoryMockSttAdapter()


def build_tts_provider(settings: Settings) -> TextToSpeechPort:
    if settings.allow_paid_models and settings.openai_api_key:
        return OpenAiTtsAdapter(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout_seconds=settings.openai_timeout_seconds,
        )
    return SilentWavTtsAdapter()

from abc import ABC, abstractmethod

from atlashub_intelligence.modules.voice.domain.models import TranscriptionResult


class SpeechToTextPort(ABC):
    """Port for speech-to-text transcription providers."""

    @abstractmethod
    async def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str = "utterance.webm",
    ) -> TranscriptionResult:
        raise NotImplementedError

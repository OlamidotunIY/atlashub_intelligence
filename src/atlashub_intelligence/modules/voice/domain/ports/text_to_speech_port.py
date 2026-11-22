from abc import ABC, abstractmethod

from atlashub_intelligence.modules.voice.domain.models import SpeechSynthesisResult


class TextToSpeechPort(ABC):
    """Port for text-to-speech synthesis providers."""

    @abstractmethod
    async def synthesize(
        self,
        *,
        text: str,
        voice_name: str = "alloy",
    ) -> SpeechSynthesisResult:
        raise NotImplementedError

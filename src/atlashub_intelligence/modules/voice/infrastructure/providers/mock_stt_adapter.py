from atlashub_intelligence.modules.voice.domain.models import TranscriptionResult
from atlashub_intelligence.modules.voice.domain.ports import SpeechToTextPort


class InMemoryMockSttAdapter(SpeechToTextPort):
    """Deterministic local STT adapter for tests and offline development."""

    async def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str = "utterance.webm",
    ) -> TranscriptionResult:
        decoded = ""
        if audio_bytes.startswith(b"TEXT:"):
            decoded = audio_bytes[5:].decode("utf-8", errors="ignore").strip()
        transcript = decoded or "How is my business health?"
        return TranscriptionResult(
            text=transcript,
            language="en",
            duration_seconds=1.2,
            provider="mock-stt",
            model="local-mock-stt-v1",
        )

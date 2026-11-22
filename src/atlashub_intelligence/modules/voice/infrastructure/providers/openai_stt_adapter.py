import httpx

from atlashub_intelligence.modules.voice.domain.models import TranscriptionResult
from atlashub_intelligence.modules.voice.domain.ports import SpeechToTextPort
from atlashub_intelligence.shared.domain.errors import ExternalServiceError


class OpenAiSttAdapter(SpeechToTextPort):
    """OpenAI audio transcription adapter."""

    _ENDPOINT = "https://api.openai.com/v1/audio/transcriptions"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini-transcribe",
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds

    async def transcribe(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        filename: str = "utterance.webm",
    ) -> TranscriptionResult:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        files = {"file": (filename, audio_bytes, mime_type)}
        data = {"model": self._model}

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(self._ENDPOINT, headers=headers, files=files, data=data)
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                f"OpenAI STT network error: {exc}",
                code="STT_UNAVAILABLE",
            ) from exc

        if resp.status_code >= 400:
            raise ExternalServiceError(
                f"OpenAI STT failed with HTTP {resp.status_code}: {resp.text[:240]}",
                code="STT_FAILED",
            )

        payload = resp.json()
        return TranscriptionResult(
            text=str(payload.get("text") or "").strip(),
            language=payload.get("language"),
            provider="openai",
            model=self._model,
        )

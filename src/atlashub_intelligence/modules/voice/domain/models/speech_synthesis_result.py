from pydantic import BaseModel


class SpeechSynthesisResult(BaseModel):
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    provider: str
    model: str

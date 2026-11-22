from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class ExtractedAcousticSignals(BaseModel):
    embedding: list[float] = Field(min_length=16)
    liveness_score: float = Field(ge=0.0, le=1.0)
    diarization_speaker_count: int = Field(default=1, ge=0)


class SpeakerSignalExtractorPort(ABC):
    """Extracts acoustic embeddings, anti-spoof liveness, and diarization speaker counts."""

    @abstractmethod
    async def extract(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        metadata: dict[str, str] | None = None,
    ) -> ExtractedAcousticSignals:
        raise NotImplementedError

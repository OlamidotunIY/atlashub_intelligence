from abc import ABC, abstractmethod

from atlashub_intelligence.modules.speaker_risk.domain.models import EnrolledVoiceProfile


class VoiceProfileStorePort(ABC):
    """Port for persisting encrypted voice embeddings with strict tenant/user isolation."""

    @abstractmethod
    async def save(self, profile: EnrolledVoiceProfile) -> EnrolledVoiceProfile:
        raise NotImplementedError

    @abstractmethod
    async def get_active(self, *, user_id: str, org_id: str | None) -> EnrolledVoiceProfile | None:
        raise NotImplementedError

    @abstractmethod
    async def revoke_and_delete(self, *, user_id: str, org_id: str | None) -> bool:
        raise NotImplementedError

    @abstractmethod
    def encrypt_embedding(self, embedding: list[float]) -> str:
        raise NotImplementedError

    @abstractmethod
    def decrypt_embedding(self, encrypted_token: str) -> list[float]:
        raise NotImplementedError

import base64
import json
from hashlib import sha256

from cryptography.fernet import Fernet

from atlashub_intelligence.modules.speaker_risk.domain.models import EnrolledVoiceProfile
from atlashub_intelligence.modules.speaker_risk.domain.ports import VoiceProfileStorePort


class InMemoryEncryptedVoiceProfileStore(VoiceProfileStorePort):
    """Encrypted, consent-gated store keyed strictly by (user_id, org_id)."""

    def __init__(self, *, encryption_secret: str) -> None:
        key_bytes = base64.urlsafe_b64encode(sha256(encryption_secret.encode("utf-8")).digest())
        self._fernet = Fernet(key_bytes)
        self._profiles: dict[tuple[str, str | None], EnrolledVoiceProfile] = {}

    async def save(self, profile: EnrolledVoiceProfile) -> EnrolledVoiceProfile:
        self._profiles[(profile.user_id, profile.org_id)] = profile
        return profile

    async def get_active(self, *, user_id: str, org_id: str | None) -> EnrolledVoiceProfile | None:
        profile = self._profiles.get((user_id, org_id))
        if profile is None or profile.revoked:
            return None
        return profile

    async def revoke_and_delete(self, *, user_id: str, org_id: str | None) -> bool:
        removed = self._profiles.pop((user_id, org_id), None)
        return removed is not None

    def encrypt_embedding(self, embedding: list[float]) -> str:
        raw = json.dumps(embedding).encode("utf-8")
        return self._fernet.encrypt(raw).decode("ascii")

    def decrypt_embedding(self, encrypted_token: str) -> list[float]:
        decrypted = self._fernet.decrypt(encrypted_token.encode("ascii"))
        loaded = json.loads(decrypted.decode("utf-8"))
        return [float(x) for x in loaded]

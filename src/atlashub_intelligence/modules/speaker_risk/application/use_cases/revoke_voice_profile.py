from atlashub_intelligence.modules.speaker_risk.domain.ports import VoiceProfileStorePort
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class RevokeVoiceProfileUseCase:
    """Revokes consent and purges stored voice profile templates immediately."""

    def __init__(self, *, store: VoiceProfileStorePort) -> None:
        self._store = store

    async def execute(self, *, principal_context: PrincipalContextClaims) -> bool:
        return await self._store.revoke_and_delete(
            user_id=principal_context.user_id,
            org_id=principal_context.org_id,
        )

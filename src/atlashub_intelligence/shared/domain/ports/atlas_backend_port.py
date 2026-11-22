from abc import ABC, abstractmethod
from typing import Any


class AtlasBackendPort(ABC):
    """Port defining internal communication with the authoritative AtlasHub Java backend."""

    @abstractmethod
    async def ping_health(self) -> bool:
        ...

    @abstractmethod
    async def list_authorized_tools(
        self,
        *,
        principal_context_token: str,
        conversation_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def execute_authorized_tool(
        self,
        *,
        principal_context_token: str,
        tool_id: str,
        tool_version: str,
        arguments: dict[str, Any],
        idempotency_key: str,
        correlation_id: str,
        approved_action_id: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def check_ai_quota(
        self,
        *,
        principal_context_token: str,
        requested_credits: int,
        correlation_id: str,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def consume_ai_credits(
        self,
        *,
        principal_context_token: str,
        credits: int,
        reason: str,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        ...

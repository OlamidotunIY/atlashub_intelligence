from abc import ABC, abstractmethod
from typing import Any

from atlashub_intelligence.modules.agent.domain.models import ToolSpec
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ToolRegistryPort(ABC):
    """Discovers RBAC-authorized backend tools and executes read-only operations."""

    @abstractmethod
    async def list_tools(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        raw_principal_context_token: str | None = None,
        correlation_id: str | None = None,
        permitted_tools: list[dict[str, Any]] | None = None,
    ) -> list[ToolSpec]:
        raise NotImplementedError

    @abstractmethod
    async def execute_read_tool(
        self,
        *,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        principal_context: PrincipalContextClaims,
        raw_principal_context_token: str | None,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        raise NotImplementedError

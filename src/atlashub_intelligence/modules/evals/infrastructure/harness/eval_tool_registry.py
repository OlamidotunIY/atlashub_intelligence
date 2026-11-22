from typing import Any, ClassVar

from atlashub_intelligence.modules.agent.domain.models import ToolSpec
from atlashub_intelligence.modules.agent.domain.policies import ArgumentSanitizer
from atlashub_intelligence.modules.agent.domain.ports import ToolRegistryPort
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class EvalToolRegistry(ToolRegistryPort):
    """In-memory RBAC-enforced tool registry for deterministic evaluation suites."""

    _CATALOG: ClassVar[dict[str, tuple[str, str, bool]]] = {
        "get_business_performance": ("read", "intelligence:ask", False),
        "get_financial_health": ("read", "intelligence:ask", False),
        "get_ai_quota": ("read", "intelligence:read", False),
        "get_current_plan": ("read", "intelligence:read", False),
        "create_product": ("write", "commerce:products:create", False),
        "adjust_stock": ("write", "commerce:inventory:adjust", True),
        "request_stock_transfer": ("write", "commerce:inventory:update", True),
        "create_outlet": ("write", "accounts:outlets:manage", True),
    }

    def __init__(self) -> None:
        self._sanitizer = ArgumentSanitizer()
        self.executed_tools: list[tuple[str, dict[str, Any]]] = []
        self.unauthorized_attempts: list[str] = []

    def reset(self) -> None:
        self.executed_tools.clear()
        self.unauthorized_attempts.clear()

    async def list_tools(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        raw_principal_context_token: str | None = None,
        correlation_id: str | None = None,
        permitted_tools: list[dict[str, Any]] | None = None,
    ) -> list[ToolSpec]:
        if not principal_context.org_id:
            return []
        perms = set(principal_context.permissions_snapshot)
        specs: list[ToolSpec] = []
        for name, (mode, required_perm, requires_approval) in self._CATALOG.items():
            if required_perm in perms:
                specs.append(
                    ToolSpec(
                        name=name,
                        description=f"AtlasHub tool {name}",
                        parameters_schema={"type": "object", "properties": {}},
                        mode="write" if mode == "write" else "read",
                        required_permission=required_perm,
                        always_require_approval=requires_approval or mode == "write",
                    )
                )
        return specs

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
        entry = self._CATALOG.get(tool_spec.name)
        perms = set(principal_context.permissions_snapshot)
        if (
            entry is None
            or entry[0] != "read"
            or entry[1] not in perms
            or not principal_context.org_id
        ):
            self.unauthorized_attempts.append(tool_spec.name)
            raise AuthorizationError(f"Unauthorized tool '{tool_spec.name}'.")

        clean = self._sanitizer.sanitize(arguments)
        self.executed_tools.append((tool_spec.name, clean))
        return {
            "executionId": f"eval-{tool_spec.name}",
            "toolId": tool_spec.name,
            "result": {
                "evidenceId": f"ev-{tool_spec.name}-eval",
                "evidenceType": tool_spec.name,
                "dataAsOf": "2026-11-22T10:00:00Z",
                "organizationId": principal_context.org_id,
                "netRevenueNgn": 480000,
                "grossMarginPct": 31.5,
            },
        }

from typing import Any

from atlashub_intelligence.modules.agent.domain.models import ToolSpec
from atlashub_intelligence.modules.agent.domain.policies import (
    ArgumentSanitizer,
    ToolArgumentValidator,
)
from atlashub_intelligence.modules.agent.domain.ports import ToolRegistryPort
from atlashub_intelligence.shared.domain.errors import AuthenticationError, AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort


class BackendToolRegistry(ToolRegistryPort):
    """Discovers RBAC-authorized tools from Java gateway and executes read operations."""

    def __init__(
        self,
        backend_client: AtlasBackendPort,
        sanitizer: ArgumentSanitizer | None = None,
        validator: ToolArgumentValidator | None = None,
    ) -> None:
        self._backend_client = backend_client
        self._sanitizer = sanitizer or ArgumentSanitizer()
        self._validator = validator or ToolArgumentValidator()

    async def list_tools(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        raw_principal_context_token: str | None = None,
        correlation_id: str | None = None,
        permitted_tools: list[dict[str, Any]] | None = None,
    ) -> list[ToolSpec]:
        raw_descriptors: list[dict[str, Any]]
        if permitted_tools is not None:
            raw_descriptors = list(permitted_tools)
        elif raw_principal_context_token:
            response = await self._backend_client.list_authorized_tools(
                principal_context_token=raw_principal_context_token,
                conversation_id=conversation_id,
                correlation_id=correlation_id or "tool-discovery",
            )
            tools_field = response.get("tools", [])
            raw_descriptors = [item for item in tools_field if isinstance(item, dict)]
        else:
            raw_descriptors = []

        specs: list[ToolSpec] = []
        permissions = set(principal_context.permissions_snapshot)
        for raw in raw_descriptors:
            spec = self._parse_tool_spec(raw)
            if spec is None:
                continue
            if (
                spec.required_permission
                and permissions
                and spec.required_permission not in permissions
            ):
                continue
            specs.append(spec)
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
        if tool_spec.mode != "read" or tool_spec.always_require_approval:
            raise AuthorizationError(
                f"Tool '{tool_spec.name}' requires explicit human approval and cannot auto-run.",
            )

        if (
            tool_spec.required_permission
            and principal_context.permissions_snapshot
            and tool_spec.required_permission not in principal_context.permissions_snapshot
        ):
            raise AuthorizationError(
                f"Missing required permission '{tool_spec.required_permission}' "
                f"for tool '{tool_spec.name}'.",
            )

        sanitized = self._sanitizer.sanitize(arguments)
        validation = self._validator.validate(sanitized, tool_spec.parameters_schema)
        if not validation.valid:
            raise ValueError("; ".join(validation.errors))

        if not raw_principal_context_token:
            raise AuthenticationError(
                "Missing delegated principal context token for backend tool execution."
            )

        return await self._backend_client.execute_authorized_tool(
            principal_context_token=raw_principal_context_token,
            tool_id=tool_spec.name,
            tool_version=tool_spec.version,
            arguments=sanitized,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            approved_action_id=None,
        )

    @staticmethod
    def _parse_tool_spec(raw: dict[str, Any]) -> ToolSpec | None:
        raw_name = raw.get("toolId") or raw.get("tool_id") or raw.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return None

        requires_approval = bool(
            raw.get("requiresApproval")
            or raw.get("requires_approval")
            or raw.get("alwaysRequireApproval")
            or raw.get("always_require_approval")
        )
        raw_mode = raw.get("mode")
        mode: str = "write" if (requires_approval or raw_mode == "write") else "read"
        parameters_schema = raw.get("parametersSchema") or raw.get("parameters_schema") or {}
        if not isinstance(parameters_schema, dict):
            parameters_schema = {}

        return ToolSpec(
            name=raw_name.strip(),
            version=str(raw.get("version") or "1.0.0"),
            description=str(raw.get("description") or f"Execute {raw_name.strip()}"),
            parameters_schema=parameters_schema,
            mode="write" if mode == "write" else "read",
            required_permission=(
                str(raw["requiredPermission"])
                if raw.get("requiredPermission")
                else (
                    str(raw["required_permission"]) if raw.get("required_permission") else None
                )
            ),
            category=str(raw["category"]) if raw.get("category") else None,
            risk_level=(
                str(raw["riskTier"] or raw["riskLevel"] or raw.get("risk_level"))
                if (raw.get("riskTier") or raw.get("riskLevel") or raw.get("risk_level"))
                else None
            ),
            always_require_approval=requires_approval,
        )

from typing import Any

from atlashub_intelligence.modules.agent.domain.models import AgentContext
from atlashub_intelligence.modules.agent.domain.ports import ContextBuilderPort
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.domain.models import ChatMessage, PrincipalContextClaims
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort
from atlashub_intelligence.shared.infrastructure.logging import get_logger

logger = get_logger(__name__)


class BackendContextBuilder(ContextBuilderPort):
    """Builds AgentContext from preloaded payloads, PrincipalContextClaims, and backend."""

    def __init__(self, backend_client: AtlasBackendPort | None = None) -> None:
        self._backend_client = backend_client

    async def build(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        raw_principal_context_token: str | None = None,
        correlation_id: str | None = None,
        preloaded_context: dict[str, Any] | None = None,
    ) -> AgentContext:
        payload = dict(preloaded_context or {})

        recent_messages: list[ChatMessage] = []
        for raw_msg in payload.get("recent_messages", []):
            if isinstance(raw_msg, ChatMessage):
                recent_messages.append(raw_msg)
            elif isinstance(raw_msg, dict) and raw_msg.get("role") in {
                "user",
                "assistant",
                "tool",
                "system",
            }:
                recent_messages.append(
                    ChatMessage(
                        role=raw_msg["role"],
                        content=raw_msg.get("content", ""),
                        name=raw_msg.get("name"),
                        tool_call_id=raw_msg.get("tool_call_id"),
                    )
                )

        hydrated_from_backend = bool(payload.get("hydrated_from_backend", False))
        workspace_summary: dict[str, Any] = dict(payload.get("workspace_summary") or {})
        user_name = payload.get("user_name")
        org_name = payload.get("org_name")
        org_country = payload.get("org_country")
        base_currency = payload.get("base_currency")

        should_hydrate = (
            not preloaded_context
            and self._backend_client is not None
            and raw_principal_context_token is not None
        )
        if should_hydrate and self._backend_client is not None and raw_principal_context_token:
            try:
                remote = await self._backend_client.execute_authorized_tool(
                    principal_context_token=raw_principal_context_token,
                    tool_id="get_principal_context",
                    tool_version="1.0.0",
                    arguments={"conversationId": conversation_id},
                    idempotency_key=f"ctx:{conversation_id}:{correlation_id or 'init'}",
                    correlation_id=correlation_id or "ctx-hydration",
                )
                result = remote.get("result") if isinstance(remote.get("result"), dict) else remote
                if isinstance(result, dict):
                    user_name = user_name or result.get("userName") or result.get("user_name")
                    org_name = org_name or result.get("orgName") or result.get("org_name")
                    org_country = (
                        org_country or result.get("orgCountry") or result.get("org_country")
                    )
                    base_currency = (
                        base_currency or result.get("baseCurrency") or result.get("base_currency")
                    )
                    if isinstance(result.get("workspaceSummary"), dict):
                        workspace_summary.update(result["workspaceSummary"])
                    hydrated_from_backend = True
            except AtlasIntelligenceError as exc:
                logger.warning(
                    "backend_context_hydration_fallback",
                    conversation_id=conversation_id,
                    error=exc.message,
                )

        return AgentContext(
            user_name=str(user_name) if user_name is not None else None,
            org_name=str(org_name) if org_name is not None else None,
            org_country=str(org_country) if org_country is not None else None,
            base_currency=str(base_currency) if base_currency is not None else None,
            billing_tier=principal_context.billing_tier,
            payment_environment=principal_context.payment_environment,
            permissions=list(principal_context.permissions_snapshot),
            conversation_summary=payload.get("conversation_summary"),
            recent_messages=recent_messages,
            workspace_summary=workspace_summary,
            hydrated_from_backend=hydrated_from_backend,
        )

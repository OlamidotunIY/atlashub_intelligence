import json
from typing import Any
from urllib.parse import urlencode

import grpc
import httpx
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Struct

from atlashub_intelligence.shared.domain.errors import (
    AuthenticationError,
    AuthorizationError,
    ExternalServiceError,
)
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort
from atlashub_intelligence.shared.infrastructure.clients.gen.atlashub.intelligence.v1alpha1 import (
    tool_gateway_pb2,
    tool_gateway_pb2_grpc,
)
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import ServiceAuthManager, canonical_json


class JavaToolGatewayClient(AtlasBackendPort):
    """Dual gRPC (tool gateway) + pooled HTTP/2 client for AtlasHub Java backend."""

    def __init__(
        self,
        *,
        settings: Settings,
        auth_manager: ServiceAuthManager,
        http_client: httpx.AsyncClient | None = None,
        grpc_channel: grpc.aio.Channel | None = None,
    ) -> None:
        self._settings = settings
        self._auth = auth_manager
        self._use_grpc = settings.atlashub_backend_use_grpc
        self._owns_http = http_client is None
        self._owns_grpc = grpc_channel is None and self._use_grpc

        self._http = http_client or httpx.AsyncClient(
            base_url=settings.atlashub_backend_internal_url.rstrip("/"),
            http2=settings.atlashub_backend_http2,
            timeout=httpx.Timeout(settings.atlashub_backend_timeout_seconds),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30.0,
            ),
            headers={"Accept": "application/json"},
        )
        self._grpc_channel: grpc.aio.Channel | None = grpc_channel
        if self._grpc_channel is None and self._use_grpc:
            self._grpc_channel = grpc.aio.insecure_channel(
                settings.atlashub_backend_grpc_target
            )

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()
        if self._owns_grpc and self._grpc_channel is not None:
            await self._grpc_channel.close()

    async def ping_health(self) -> bool:
        try:
            response = await self._http.get("/actuator/health", timeout=3.0)
            return response.status_code < 400
        except httpx.HTTPError:
            return False

    async def list_authorized_tools(
        self,
        *,
        principal_context_token: str,
        conversation_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        if self._use_grpc and self._grpc_channel is not None:
            return await self._grpc_list_authorized_tools(
                principal_context_token=principal_context_token,
                conversation_id=conversation_id,
                correlation_id=correlation_id,
            )

        return await self._http_request(
            method="GET",
            path="/internal/ai/tools",
            query={"conversationId": conversation_id},
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
        )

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
        if self._use_grpc and self._grpc_channel is not None:
            return await self._grpc_execute_authorized_tool(
                principal_context_token=principal_context_token,
                tool_id=tool_id,
                tool_version=tool_version,
                arguments=arguments,
                idempotency_key=idempotency_key,
                correlation_id=correlation_id,
                approved_action_id=approved_action_id,
            )

        payload: dict[str, Any] = {
            "toolId": tool_id,
            "toolVersion": tool_version,
            "idempotencyKey": idempotency_key,
            "arguments": arguments,
        }
        if approved_action_id is not None:
            payload["approvedActionId"] = approved_action_id

        return await self._http_request(
            method="POST",
            path="/internal/ai/tools/execute",
            json_body=payload,
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
        )

    async def check_ai_quota(
        self,
        *,
        principal_context_token: str,
        requested_credits: int,
        correlation_id: str,
    ) -> dict[str, Any]:
        return await self._http_request(
            method="GET",
            path="/api/v1/billing/ai/quota",
            query={"requestedCredits": str(requested_credits)},
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
        )

    async def consume_ai_credits(
        self,
        *,
        principal_context_token: str,
        credits: int,
        reason: str,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        return await self._http_request(
            method="POST",
            path="/api/v1/billing/ai/consume",
            json_body={"credits": credits, "reason": reason},
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
        )

    async def _grpc_list_authorized_tools(
        self,
        *,
        principal_context_token: str,
        conversation_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        stub = tool_gateway_pb2_grpc.AuthorizedToolGatewayServiceStub(  # type: ignore[no-untyped-call]
            self._grpc_channel
        )
        req = tool_gateway_pb2.ListAuthorizedToolsRequest(conversation_id=conversation_id)
        metadata = self._build_grpc_metadata(
            rpc_path="/atlashub.intelligence.v1alpha1.AuthorizedToolGatewayService/ListAuthorizedTools",
            body=req.SerializeToString(deterministic=True),
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
        )
        try:
            resp = await stub.ListAuthorizedTools(
                req,
                timeout=self._settings.atlashub_backend_timeout_seconds,
                metadata=metadata,
            )
        except grpc.aio.AioRpcError as exc:
            self._raise_mapped_grpc_error(exc, "ListAuthorizedTools")

        tools: list[dict[str, Any]] = []
        for desc in resp.tools:
            try:
                schema = json.loads(desc.arguments_schema_json or "{}")
            except json.JSONDecodeError:
                schema = {}
            tools.append(
                {
                    "toolId": desc.tool_id,
                    "version": desc.version,
                    "description": desc.display_description,
                    "parametersSchema": schema,
                    "requiresApproval": desc.requires_approval,
                }
            )
        return {"tools": tools}

    async def _grpc_execute_authorized_tool(
        self,
        *,
        principal_context_token: str,
        tool_id: str,
        tool_version: str,
        arguments: dict[str, Any],
        idempotency_key: str,
        correlation_id: str,
        approved_action_id: str | None,
    ) -> dict[str, Any]:
        stub = tool_gateway_pb2_grpc.AuthorizedToolGatewayServiceStub(  # type: ignore[no-untyped-call]
            self._grpc_channel
        )
        args_struct = Struct()
        if arguments:
            ParseDict(arguments, args_struct)

        req = tool_gateway_pb2.ExecuteAuthorizedToolRequest(
            tool_id=tool_id,
            tool_version=tool_version,
            idempotency_key=idempotency_key,
            approved_action_id=approved_action_id or "",
            arguments=args_struct,
        )
        metadata = self._build_grpc_metadata(
            rpc_path="/atlashub.intelligence.v1alpha1.AuthorizedToolGatewayService/ExecuteAuthorizedTool",
            body=req.SerializeToString(deterministic=True),
            principal_context_token=principal_context_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
        )
        try:
            resp = await stub.ExecuteAuthorizedTool(
                req,
                timeout=self._settings.atlashub_backend_timeout_seconds,
                metadata=metadata,
            )
        except grpc.aio.AioRpcError as exc:
            self._raise_mapped_grpc_error(exc, f"ExecuteAuthorizedTool({tool_id})")

        result_dict = MessageToDict(resp.result) if resp.HasField("result") else {}
        status_name = tool_gateway_pb2.ExecuteAuthorizedToolResponse.Status.Name(resp.status)
        return {
            "status": status_name,
            "result": result_dict,
            "evidenceReference": resp.evidence_reference,
            "errorCode": resp.error_code or None,
        }

    def _build_grpc_metadata(
        self,
        *,
        rpc_path: str,
        body: bytes,
        principal_context_token: str,
        correlation_id: str,
        idempotency_key: str | None = None,
    ) -> list[tuple[str, str]]:
        signed = self._auth.sign_outbound_headers(
            method="GRPC",
            path=rpc_path,
            body=body,
            correlation_id=correlation_id,
            principal_context_token=principal_context_token,
            idempotency_key=idempotency_key,
        )
        return [(key.lower(), value) for key, value in signed.items()]

    @staticmethod
    def _raise_mapped_grpc_error(exc: grpc.aio.AioRpcError, operation: str) -> None:
        code = exc.code()
        detail = exc.details() or str(exc)
        if code == grpc.StatusCode.DEADLINE_EXCEEDED:
            raise ExternalServiceError(
                f"gRPC timeout calling {operation}: {detail}",
                status_code=504,
                code="BACKEND_TIMEOUT",
            ) from exc
        if code == grpc.StatusCode.UNAUTHENTICATED:
            raise AuthenticationError(f"gRPC unauthenticated on {operation}: {detail}") from exc
        if code == grpc.StatusCode.PERMISSION_DENIED:
            raise AuthorizationError(f"gRPC permission denied on {operation}: {detail}") from exc
        raise ExternalServiceError(
            f"gRPC error ({code.name}) calling {operation}: {detail}",
            status_code=502,
            code="BACKEND_GRPC_ERROR",
            details={"grpc_status": code.name},
        ) from exc

    async def _http_request(
        self,
        *,
        method: str,
        path: str,
        query: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        principal_context_token: str | None = None,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        signed_path = f"{path}?{urlencode(query)}" if query else path
        body_bytes = canonical_json(json_body).encode("utf-8") if json_body is not None else b""

        headers = self._auth.sign_outbound_headers(
            method=method,
            path=signed_path,
            body=body_bytes,
            correlation_id=correlation_id,
            principal_context_token=principal_context_token,
            idempotency_key=idempotency_key,
        )
        if json_body is not None:
            headers["Content-Type"] = "application/json"

        try:
            response = await self._http.request(
                method=method,
                url=signed_path,
                content=body_bytes if json_body is not None else None,
                headers=headers,
            )
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                f"Timed out calling atlashub-backend {method} {path}.",
                status_code=504,
                code="BACKEND_TIMEOUT",
            ) from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                f"Transport error calling atlashub-backend {method} {path}: {exc}",
                status_code=502,
                code="BACKEND_UNREACHABLE",
            ) from exc

        if response.status_code >= 400:
            raise ExternalServiceError(
                f"atlashub-backend returned HTTP {response.status_code} for {method} {path}.",
                status_code=response.status_code if response.status_code < 500 else 502,
                code="BACKEND_HTTP_ERROR",
                details={"status": response.status_code, "body": response.text[:500]},
            )

        if not response.content:
            return {}
        parsed = response.json()
        return parsed if isinstance(parsed, dict) else {"data": parsed}

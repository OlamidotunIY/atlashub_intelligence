import json
from typing import Any

import grpc
import httpx
import pytest
import respx
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Struct

from atlashub_intelligence.shared.domain.errors import (
    AuthorizationError,
    ExternalServiceError,
)
from atlashub_intelligence.shared.infrastructure.clients import JavaToolGatewayClient
from atlashub_intelligence.shared.infrastructure.clients.gen.atlashub.intelligence.v1alpha1 import (
    tool_gateway_pb2,
    tool_gateway_pb2_grpc,
)
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import ServiceAuthManager


class _FakeAuthorizedToolGatewayServicer(
    tool_gateway_pb2_grpc.AuthorizedToolGatewayServiceServicer
):
    def __init__(self) -> None:
        self.last_metadata: dict[str, str] = {}
        self.fail_with: grpc.StatusCode | None = None

    async def ListAuthorizedTools(
        self,
        request: tool_gateway_pb2.ListAuthorizedToolsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> tool_gateway_pb2.ListAuthorizedToolsResponse:
        self.last_metadata = {k: str(v) for k, v in context.invocation_metadata()}
        if self.fail_with is not None:
            await context.abort(self.fail_with, "simulated error")
        return tool_gateway_pb2.ListAuthorizedToolsResponse(
            tools=[
                tool_gateway_pb2.AuthorizedToolDescriptor(
                    tool_id="get_business_performance",
                    version="1.0.0",
                    display_description=f"Performance metrics for {request.conversation_id}",
                    arguments_schema_json=json.dumps(
                        {"type": "object", "properties": {"asOfDate": {"type": "string"}}}
                    ),
                    requires_approval=False,
                )
            ]
        )

    async def ExecuteAuthorizedTool(
        self,
        request: tool_gateway_pb2.ExecuteAuthorizedToolRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> tool_gateway_pb2.ExecuteAuthorizedToolResponse:
        self.last_metadata = {k: str(v) for k, v in context.invocation_metadata()}
        if self.fail_with is not None:
            await context.abort(self.fail_with, "simulated execution denial")
        args = MessageToDict(request.arguments)
        payload = Struct()
        ParseDict(
            {
                "tool": request.tool_id,
                "echoArgs": args,
                "totalNetRevenue": 1250000,
                "currency": "NGN",
            },
            payload,
        )
        return tool_gateway_pb2.ExecuteAuthorizedToolResponse(
            status=tool_gateway_pb2.ExecuteAuthorizedToolResponse.STATUS_COMPLETED,
            result=payload,
            evidence_reference="snap_9001",
            error_code="",
        )


async def test_grpc_list_and_execute_authorized_tool_round_trip(
    test_settings: Settings,
) -> None:
    server = grpc.aio.server()
    servicer = _FakeAuthorizedToolGatewayServicer()
    tool_gateway_pb2_grpc.add_AuthorizedToolGatewayServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()

    try:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
        auth = ServiceAuthManager(test_settings)
        client = JavaToolGatewayClient(
            settings=test_settings,
            auth_manager=auth,
            grpc_channel=channel,
        )

        tools_resp = await client.list_authorized_tools(
            principal_context_token="ctx-token-1",
            conversation_id="conv-100",
            correlation_id="corr-100",
        )
        assert len(tools_resp["tools"]) == 1
        assert tools_resp["tools"][0]["toolId"] == "get_business_performance"
        assert tools_resp["tools"][0]["requiresApproval"] is False
        assert servicer.last_metadata["x-atlashub-principal-context"] == "ctx-token-1"
        assert servicer.last_metadata["x-correlation-id"] == "corr-100"
        assert "x-atlashub-service-auth" in servicer.last_metadata
        assert "x-atlashub-signature" in servicer.last_metadata

        exec_resp = await client.execute_authorized_tool(
            principal_context_token="ctx-token-1",
            tool_id="get_business_performance",
            tool_version="1.0.0",
            arguments={"asOfDate": "2026-11-22"},
            idempotency_key="idem-1",
            correlation_id="corr-101",
        )
        assert exec_resp["status"] == "STATUS_COMPLETED"
        assert exec_resp["evidenceReference"] == "snap_9001"
        assert exec_resp["result"]["totalNetRevenue"] == 1250000
        assert exec_resp["result"]["echoArgs"] == {"asOfDate": "2026-11-22"}
        assert servicer.last_metadata["idempotency-key"] == "idem-1"

        servicer.fail_with = grpc.StatusCode.PERMISSION_DENIED
        with pytest.raises(AuthorizationError):
            await client.execute_authorized_tool(
                principal_context_token="ctx-token-1",
                tool_id="get_business_performance",
                tool_version="1.0.0",
                arguments={},
                idempotency_key="idem-2",
                correlation_id="corr-102",
            )

        servicer.fail_with = grpc.StatusCode.DEADLINE_EXCEEDED
        with pytest.raises(ExternalServiceError) as exc_info:
            await client.list_authorized_tools(
                principal_context_token="ctx-token-1",
                conversation_id="conv-100",
                correlation_id="corr-103",
            )
        assert exc_info.value.status_code == 504

        await channel.close()
        await client.aclose()
    finally:
        await server.stop(grace=0)


@respx.mock
async def test_http_billing_quota_consume_and_http_tool_fallback(
    test_settings: Settings,
) -> None:
    http_settings = test_settings.model_copy(
        update={
            "atlashub_backend_use_grpc": False,
            "atlashub_backend_internal_url": "http://java-backend.test",
        }
    )
    auth = ServiceAuthManager(http_settings)
    async with httpx.AsyncClient(base_url="http://java-backend.test") as http_client:
        client = JavaToolGatewayClient(
            settings=http_settings,
            auth_manager=auth,
            http_client=http_client,
        )

        respx.get("http://java-backend.test/actuator/health").mock(
            return_value=httpx.Response(200, json={"status": "UP"})
        )
        assert await client.ping_health() is True

        respx.get(
            "http://java-backend.test/api/v1/billing/ai/quota",
            params={"requestedCredits": "1"},
        ).mock(return_value=httpx.Response(200, json={"data": {"remainingCredits": 499}}))
        quota = await client.check_ai_quota(
            principal_context_token="ctx-1",
            requested_credits=1,
            correlation_id="corr-q1",
        )
        assert quota["data"]["remainingCredits"] == 499

        respx.post("http://java-backend.test/api/v1/billing/ai/consume").mock(
            return_value=httpx.Response(200, json={"success": True})
        )
        consumed = await client.consume_ai_credits(
            principal_context_token="ctx-1",
            credits=1,
            reason="AskBusinessQuestion",
            idempotency_key="idem-c1",
            correlation_id="corr-c1",
        )
        assert consumed["success"] is True

        respx.post("http://java-backend.test/internal/ai/tools/execute").mock(
            return_value=httpx.Response(
                200,
                json={"status": "STATUS_COMPLETED", "result": {"ok": True}},
            )
        )
        tool_out = await client.execute_authorized_tool(
            principal_context_token="ctx-1",
            tool_id="get_business_performance",
            tool_version="1.0.0",
            arguments={"asOfDate": "2026-11-22"},
            idempotency_key="idem-t1",
            correlation_id="corr-t1",
        )
        assert tool_out["status"] == "STATUS_COMPLETED"

import json
from collections.abc import AsyncIterator
from typing import Any

from httpx import ASGITransport, AsyncClient

from atlashub_intelligence.main import create_app
from atlashub_intelligence.modules.agent.application.use_cases import RunAgentTurnUseCase
from atlashub_intelligence.modules.agent.domain.policies import (
    ArgumentSanitizer,
    EvidenceGroundingPolicy,
    IntentClassifier,
    PromptDifficultyEvaluator,
    ToolArgumentValidator,
)
from atlashub_intelligence.modules.agent.infrastructure.context import BackendContextBuilder
from atlashub_intelligence.modules.agent.infrastructure.memory import RollingConversationSummarizer
from atlashub_intelligence.modules.agent.infrastructure.prompts import AtlasPromptBuilder
from atlashub_intelligence.modules.agent.infrastructure.tools import BackendToolRegistry
from atlashub_intelligence.shared.domain.models import (
    LLMRequest,
    LLMResponse,
    PrincipalContextClaims,
    StreamChunk,
    TokenUsage,
    ToolCall,
)
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort, LLMProviderPort
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import (
    PrincipalContextVerifier,
    ServiceAuthManager,
)


class ScriptedLLMRouter(LLMProviderPort):
    name = "scripted-router"

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.requests: list[LLMRequest] = []

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if self._responses:
            return self._responses.pop(0)
        return LLMResponse(
            provider="mock",
            model="scripted-v1",
            content="No further steps.",
            finish_reason="stop",
        )

    def stream(self, request: LLMRequest) -> AsyncIterator[StreamChunk]:
        async def _gen() -> AsyncIterator[StreamChunk]:
            yield StreamChunk(delta_text="stream", done=True)

        return _gen()

    async def health_check(self) -> bool:
        return True


class FakeBackendGateway(AtlasBackendPort):
    def __init__(self) -> None:
        self.executed_calls: list[dict[str, Any]] = []

    async def ping_health(self) -> bool:
        return True

    async def list_authorized_tools(
        self,
        *,
        principal_context_token: str,
        conversation_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {
            "tools": [
                {
                    "toolId": "get_business_health_summary",
                    "version": "1.0.0",
                    "description": "Fetch business revenue, margin, and cash summary.",
                    "requiresApproval": False,
                    "parametersSchema": {
                        "type": "object",
                        "properties": {"days": {"type": "integer", "minimum": 1}},
                        "required": ["days"],
                    },
                },
                {
                    "toolId": "submit_restock_order",
                    "version": "1.0.0",
                    "description": "Create purchase order draft.",
                    "requiresApproval": True,
                    "riskTier": "HIGH",
                    "parametersSchema": {"type": "object"},
                },
            ]
        }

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
        self.executed_calls.append(
            {
                "tool_id": tool_id,
                "arguments": arguments,
                "correlation_id": correlation_id,
            }
        )
        return {
            "executionId": "exec-901",
            "toolId": tool_id,
            "result": {
                "evidenceId": "ev-health-2026-11",
                "evidenceType": "business_health_snapshot",
                "dataAsOf": "2026-11-22T01:30:00Z",
                "revenueNgn": 2450000,
                "grossMarginPct": 28.4,
            },
        }

    async def check_ai_quota(
        self,
        *,
        principal_context_token: str,
        requested_credits: int,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {"allowed": True, "remainingCredits": 500}

    async def consume_ai_credits(
        self,
        *,
        principal_context_token: str,
        credits: int,
        reason: str,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {"success": True}


def _claims(*, org_id: str | None = "org-42") -> PrincipalContextClaims:
    return PrincipalContextClaims(
        user_id="user-1",
        org_id=org_id,
        conversation_id="conv-100",
        payment_environment="LIVE",
        permissions_snapshot=["ANALYTICS_READ", "INVENTORY_READ"],
        billing_tier="PRO",
        iat=1700000000,
        exp=1900000000,
    )


async def test_langgraph_multi_step_tool_execution_and_grounding() -> None:
    router = ScriptedLLMRouter(
        responses=[
            LLMResponse(
                provider="gemini",
                model="gemini-4-hydrogen",
                content="",
                tool_calls=[
                    ToolCall(
                        id="tc-1",
                        name="get_business_health_summary",
                        arguments={"days": 30, "orgId": "evil-other-org"},
                    ),
                    ToolCall(
                        id="tc-2",
                        name="submit_restock_order",
                        arguments={"sku": "MILK-1L", "qty": 20},
                    ),
                ],
                finish_reason="tool_calls",
                usage=TokenUsage(input_tokens=120, output_tokens=30, total_tokens=150),
            ),
            LLMResponse(
                provider="gemini",
                model="gemini-4-hydrogen",
                content=(
                    "Revenue over the last 30 days reached NGN 2,450,000 with a 28.4% gross "
                    "margin as of 2026-11-22T01:30:00Z."
                ),
                finish_reason="stop",
                usage=TokenUsage(input_tokens=200, output_tokens=45, total_tokens=245),
            ),
        ]
    )
    backend = FakeBackendGateway()
    use_case = RunAgentTurnUseCase(
        llm_router=router,
        context_builder=BackendContextBuilder(),
        tool_registry=BackendToolRegistry(
            backend_client=backend,
            sanitizer=ArgumentSanitizer(),
            validator=ToolArgumentValidator(),
        ),
        prompt_builder=AtlasPromptBuilder(),
        summarizer=RollingConversationSummarizer(),
        intent_classifier=IntentClassifier(),
        difficulty_evaluator=PromptDifficultyEvaluator(),
        grounding_policy=EvidenceGroundingPolicy(),
    )

    from atlashub_intelligence.modules.agent.domain.models import AgentTurnInput

    result = await use_case.execute(
        AgentTurnInput(
            conversation_id="conv-100",
            message="How is my business health and sales margin over the last 30 days?",
            principal_context=_claims(org_id="org-42"),
            raw_principal_context_token="delegated-jwt-token",
            preloaded_context={"org_name": "Atlas Fresh Foods", "base_currency": "NGN"},
        )
    )

    assert result.intent == "BUSINESS_HEALTH"
    assert not result.out_of_scope
    assert result.usage.total_tokens == 395
    assert len(backend.executed_calls) == 1
    # Sensitive orgId supplied by LLM must have been stripped by ArgumentSanitizer
    assert backend.executed_calls[0]["arguments"] == {"days": 30}
    assert len(result.evidence_references) == 1
    assert result.evidence_references[0].evidence_id == "ev-health-2026-11"
    assert len(result.proposals_created) == 1
    assert result.proposals_created[0].tool_name == "submit_restock_order"
    assert "Data Grounding Notice" not in result.assistant_message


async def test_zero_org_blocks_business_queries_and_allows_atlas_help() -> None:
    router = ScriptedLLMRouter(
        responses=[
            LLMResponse(
                provider="groq",
                model="openai/gpt-oss-20b",
                content="AtlasHub helps you manage POS sales, inventory, and outlets.",
                finish_reason="stop",
                usage=TokenUsage(input_tokens=50, output_tokens=15, total_tokens=65),
            )
        ]
    )
    backend = FakeBackendGateway()
    use_case = RunAgentTurnUseCase(
        llm_router=router,
        context_builder=BackendContextBuilder(),
        tool_registry=BackendToolRegistry(backend_client=backend),
        prompt_builder=AtlasPromptBuilder(),
        summarizer=RollingConversationSummarizer(),
    )

    from atlashub_intelligence.modules.agent.domain.models import AgentTurnInput

    blocked = await use_case.execute(
        AgentTurnInput(
            conversation_id="conv-no-org",
            message="Explain why my profit dropped this week",
            principal_context=_claims(org_id=None),
        )
    )
    assert blocked.intent == "PROFIT_EXPLANATION"
    assert blocked.finish_reason == "no_active_org"
    assert backend.executed_calls == []
    assert router.requests == []

    allowed_help = await use_case.execute(
        AgentTurnInput(
            conversation_id="conv-no-org",
            message="How do I use AtlasHub to create an organization?",
            principal_context=_claims(org_id=None),
        )
    )
    assert allowed_help.intent == "ATLAS_HELP"
    assert allowed_help.finish_reason == "stop"
    assert "AtlasHub helps" in allowed_help.assistant_message


async def test_http_agent_turn_and_stream_endpoints(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)

    async with app.router.lifespan_context(app):
        container = app.state.container
        # Simulate Java calling Python with peer issuer matching ai_expected_peer_issuer
        peer_settings = test_settings.model_copy(
            update={
                "ai_service_issuer": test_settings.ai_expected_peer_issuer,
                "ai_backend_audience": test_settings.ai_service_audience,
            }
        )
        peer_signer = ServiceAuthManager(peer_settings)
        verifier = PrincipalContextVerifier(test_settings)
        principal_token = verifier.mint(
            user_id="user-http-1",
            org_id="org-http-9",
            conversation_id="conv-http-1",
            permissions_snapshot=["ANALYTICS_READ"],
        )

        # Override use case backend tool list via permitted_tools in body
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            body_bytes = json.dumps(
                {
                    "conversation_id": "conv-http-1",
                    "message": "How is my business revenue overview?",
                    "preloaded_context": {"org_name": "Kano Mart", "base_currency": "NGN"},
                    "permitted_tools": [],
                }
            ).encode("utf-8")
            headers = peer_signer.sign_outbound_headers(
                method="POST",
                path="/v1/agent/turn",
                body=body_bytes,
                correlation_id="corr-http-1",
            )
            headers["X-AtlasHub-Principal-Context"] = principal_token
            headers["Content-Type"] = "application/json"

            resp = await client.post("/v1/agent/turn", content=body_bytes, headers=headers)
            assert resp.status_code == 200
            data = resp.json()
            assert data["intent"] == "BUSINESS_HEALTH"
            assert data["conversation_id"] == "conv-http-1"
            assert container.metrics.snapshot()["total_turns"] == 1

            # Stream endpoint
            stream_headers = peer_signer.sign_outbound_headers(
                method="POST",
                path="/v1/agent/turn/stream",
                body=body_bytes,
                correlation_id="corr-http-2",
            )
            stream_headers["X-AtlasHub-Principal-Context"] = principal_token
            stream_headers["Content-Type"] = "application/json"

            stream_resp = await client.post(
                "/v1/agent/turn/stream",
                content=body_bytes,
                headers=stream_headers,
            )
            assert stream_resp.status_code == 200
            assert "event: status" in stream_resp.text
            assert "event: delta" in stream_resp.text
            assert "event: done" in stream_resp.text
            assert container.metrics.snapshot()["total_turns"] == 2

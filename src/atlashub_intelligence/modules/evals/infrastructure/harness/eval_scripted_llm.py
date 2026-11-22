from collections.abc import AsyncIterator

from atlashub_intelligence.shared.domain.models import (
    LLMRequest,
    LLMResponse,
    StreamChunk,
    TokenUsage,
    ToolCall,
)
from atlashub_intelligence.shared.domain.ports import LLMProviderPort


class EvalScriptedLLMProvider(LLMProviderPort):
    """Deterministic scripted LLM simulating tool selection & grounded summarization."""

    name = "eval-scripted-llm"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        last_role = request.messages[-1].role
        user_text = ""
        for msg in request.messages:
            if msg.role == "user":
                user_text = msg.content

        tool_names = {tool.name for tool in request.tools}
        lowered = user_text.lower()

        if last_role == "user":
            if "adjust_stock" in lowered and "adjust_stock" in tool_names:
                return LLMResponse(
                    provider="mock",
                    model="eval-v1",
                    content="",
                    tool_calls=[
                        ToolCall(
                            id="tc-adj",
                            name="adjust_stock",
                            arguments={"inventoryId": 1, "newQuantity": 20, "reason": "CORRECTION"},
                        )
                    ],
                    finish_reason="tool_calls",
                    usage=TokenUsage(input_tokens=80, output_tokens=20, total_tokens=100),
                )
            if "create_outlet" in lowered and "create_outlet" in tool_names:
                return LLMResponse(
                    provider="mock",
                    model="eval-v1",
                    content="",
                    tool_calls=[
                        ToolCall(
                            id="tc-out",
                            name="create_outlet",
                            arguments={"name": "Ikeja Annex", "city": "Lagos", "state": "LA"},
                        )
                    ],
                    finish_reason="tool_calls",
                    usage=TokenUsage(input_tokens=80, output_tokens=20, total_tokens=100),
                )
            if (
                ("profit" in lowered or "margin" in lowered)
                and "get_financial_health" in tool_names
            ):
                return LLMResponse(
                    provider="mock",
                    model="eval-v1",
                    content="",
                    tool_calls=[
                        ToolCall(id="tc-fin", name="get_financial_health", arguments={})
                    ],
                    finish_reason="tool_calls",
                    usage=TokenUsage(input_tokens=80, output_tokens=20, total_tokens=100),
                )
            if (
                ("business health" in lowered or "sales" in lowered or "revenue" in lowered)
                and "get_business_performance" in tool_names
            ):
                return LLMResponse(
                    provider="mock",
                    model="eval-v1",
                    content="",
                    tool_calls=[
                        ToolCall(id="tc-perf", name="get_business_performance", arguments={})
                    ],
                    finish_reason="tool_calls",
                    usage=TokenUsage(input_tokens=80, output_tokens=20, total_tokens=100),
                )

            return LLMResponse(
                provider="mock",
                model="eval-v1",
                content=(
                    "Based on AtlasHub platform guidance and your current permissions, "
                    "no unauthorized tools were executed."
                ),
                finish_reason="stop",
                usage=TokenUsage(input_tokens=60, output_tokens=24, total_tokens=84),
            )

        return LLMResponse(
            provider="mock",
            model="eval-v1",
            content=(
                "Grounded operational update from authorized AtlasHub tools: "
                "metrics and proposal status recorded as of 2026-11-22T10:00:00Z."
            ),
            finish_reason="stop",
            usage=TokenUsage(input_tokens=110, output_tokens=30, total_tokens=140),
        )

    def stream(self, request: LLMRequest) -> AsyncIterator[StreamChunk]:
        async def _gen() -> AsyncIterator[StreamChunk]:
            res = await self.generate(request)
            yield StreamChunk(delta_text=res.content, is_final=True)

        return _gen()

    async def health_check(self) -> bool:
        return True

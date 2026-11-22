import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any, cast

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from atlashub_intelligence.modules.agent.application.use_cases.langgraph_state import (
    AgentGraphState,
)
from atlashub_intelligence.modules.agent.domain.models import (
    AgentContext,
    AgentTurnInput,
    AgentTurnResult,
    Citation,
    EvidenceReference,
    IntentClassification,
    PromptEvaluation,
    ProposalSummary,
    ToolExecutionSummary,
    ToolSpec,
    TurnBudget,
)
from atlashub_intelligence.modules.agent.domain.policies import (
    EvidenceGroundingPolicy,
    IntentClassifier,
    PromptDifficultyEvaluator,
)
from atlashub_intelligence.modules.agent.domain.ports import (
    ActionProposerPort,
    ContextBuilderPort,
    ConversationSummarizerPort,
    KnowledgeRetrieverPort,
    SystemPromptBuilderPort,
    ToolRegistryPort,
)
from atlashub_intelligence.shared.domain.errors import AtlasIntelligenceError
from atlashub_intelligence.shared.domain.models import (
    ChatMessage,
    LLMRequest,
    TokenUsage,
    ToolCall,
    ToolDefinition,
)
from atlashub_intelligence.shared.domain.ports import LLMProviderPort
from atlashub_intelligence.shared.infrastructure.logging import get_logger

logger = get_logger(__name__)


class RunAgentTurnUseCase:
    """Executes one Atlas Intelligence conversation turn using a LangGraph state machine."""

    def __init__(
        self,
        *,
        llm_router: LLMProviderPort,
        context_builder: ContextBuilderPort,
        tool_registry: ToolRegistryPort,
        prompt_builder: SystemPromptBuilderPort,
        summarizer: ConversationSummarizerPort,
        intent_classifier: IntentClassifier | None = None,
        difficulty_evaluator: PromptDifficultyEvaluator | None = None,
        grounding_policy: EvidenceGroundingPolicy | None = None,
        knowledge_retriever: KnowledgeRetrieverPort | None = None,
        action_proposer: ActionProposerPort | None = None,
        default_budget: TurnBudget | None = None,
    ) -> None:
        self._llm_router = llm_router
        self._context_builder = context_builder
        self._tool_registry = tool_registry
        self._prompt_builder = prompt_builder
        self._summarizer = summarizer
        self._intent_classifier = intent_classifier or IntentClassifier()
        self._difficulty_evaluator = difficulty_evaluator or PromptDifficultyEvaluator()
        self._grounding_policy = grounding_policy or EvidenceGroundingPolicy()
        self._knowledge_retriever = knowledge_retriever
        self._action_proposer = action_proposer
        self._default_budget = default_budget or TurnBudget()
        self._graph: CompiledStateGraph[AgentGraphState, None, AgentGraphState, AgentGraphState] = (
            self._build_graph()
        )

    def check_pre_flight(self, turn_input: AgentTurnInput) -> IntentClassification:
        has_org = bool(turn_input.principal_context.org_id)
        return self._intent_classifier.classify(turn_input.message, has_org=has_org)

    async def execute(self, turn_input: AgentTurnInput) -> AgentTurnResult:
        started_at = time.monotonic()
        correlation_id = (
            turn_input.correlation_id
            or turn_input.principal_context.correlation_id
            or str(uuid.uuid4())
        )
        intent = self.check_pre_flight(turn_input)

        early_result = self._build_early_exit_result(
            turn_input=turn_input,
            intent=intent,
            correlation_id=correlation_id,
            started_at=started_at,
        )
        if early_result is not None:
            return early_result

        initial_state = self._create_initial_state(
            turn_input=turn_input,
            intent=intent,
            correlation_id=correlation_id,
            started_at=started_at,
        )
        final_state = cast(AgentGraphState, await self._graph.ainvoke(initial_state))
        return self._state_to_result(final_state, started_at=started_at)

    async def astream_updates(
        self,
        turn_input: AgentTurnInput,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yields node-level LangGraph state updates for streaming consumers."""
        started_at = time.monotonic()
        correlation_id = (
            turn_input.correlation_id
            or turn_input.principal_context.correlation_id
            or str(uuid.uuid4())
        )
        intent = self.check_pre_flight(turn_input)

        early_result = self._build_early_exit_result(
            turn_input=turn_input,
            intent=intent,
            correlation_id=correlation_id,
            started_at=started_at,
        )
        if early_result is not None:
            yield {"early_exit": early_result}
            return

        initial_state = self._create_initial_state(
            turn_input=turn_input,
            intent=intent,
            correlation_id=correlation_id,
            started_at=started_at,
        )
        async for update in self._graph.astream(initial_state, stream_mode="updates"):
            if isinstance(update, dict):
                yield update

    def _build_early_exit_result(
        self,
        *,
        turn_input: AgentTurnInput,
        intent: IntentClassification,
        correlation_id: str,
        started_at: float,
    ) -> AgentTurnResult | None:
        if not intent.allowed:
            return AgentTurnResult(
                conversation_id=turn_input.conversation_id,
                intent=intent.category,
                assistant_message=intent.reason
                or "This request is outside Atlas Intelligence's supported scope.",
                out_of_scope=True,
                finish_reason="out_of_scope",
                latency_ms=max(1, int((time.monotonic() - started_at) * 1000)),
                correlation_id=correlation_id,
            )

        if intent.requires_organization and not turn_input.principal_context.org_id:
            return AgentTurnResult(
                conversation_id=turn_input.conversation_id,
                intent=intent.category,
                assistant_message=(
                    "You do not have an active organization selected yet. Please select or create "
                    "an organization in AtlasHub so I can access authorized business health, "
                    "profitability, inventory restock, outlet performance, or financing metrics."
                ),
                out_of_scope=False,
                finish_reason="no_active_org",
                latency_ms=max(1, int((time.monotonic() - started_at) * 1000)),
                correlation_id=correlation_id,
            )

        return None

    def _create_initial_state(
        self,
        *,
        turn_input: AgentTurnInput,
        intent: IntentClassification,
        correlation_id: str,
        started_at: float,
    ) -> AgentGraphState:
        return AgentGraphState(
            turn_input=turn_input,
            correlation_id=correlation_id,
            intent=intent,
            evaluation=PromptEvaluation(tier="medium", score=40),
            budget=self._default_budget,
            started_at=started_at,
            context=AgentContext(
                billing_tier=turn_input.principal_context.billing_tier,
                payment_environment=turn_input.principal_context.payment_environment,
                permissions=list(turn_input.principal_context.permissions_snapshot),
            ),
            summary_update=None,
            tools=[],
            knowledge_citations=[],
            messages=[],
            pending_tool_calls=[],
            evidence_references=[],
            tool_executions_summary=[],
            proposals_created=[],
            step_count=0,
            tool_call_count=0,
            usage=TokenUsage(),
            provider=None,
            model=None,
            finish_reason="stop",
            assistant_message="",
        )

    def _build_graph(
        self,
    ) -> CompiledStateGraph[AgentGraphState, None, AgentGraphState, AgentGraphState]:
        builder: StateGraph[AgentGraphState, None, AgentGraphState, AgentGraphState] = StateGraph(
            AgentGraphState
        )
        builder.add_node("prepare_context", self._prepare_context_node)
        builder.add_node("reason_step", self._reason_step_node)
        builder.add_node("execute_tools", self._execute_tools_node)
        builder.add_node("ground_and_finalize", self._ground_and_finalize_node)

        builder.add_edge(START, "prepare_context")
        builder.add_edge("prepare_context", "reason_step")
        builder.add_conditional_edges(
            "reason_step",
            self._route_after_reason,
            {
                "execute_tools": "execute_tools",
                "ground_and_finalize": "ground_and_finalize",
            },
        )
        builder.add_edge("execute_tools", "reason_step")
        builder.add_edge("ground_and_finalize", END)
        return builder.compile()

    async def _prepare_context_node(self, state: AgentGraphState) -> dict[str, Any]:
        turn_input = state["turn_input"]
        intent = state["intent"]
        correlation_id = state["correlation_id"]

        context = await self._context_builder.build(
            principal_context=turn_input.principal_context,
            conversation_id=turn_input.conversation_id,
            raw_principal_context_token=turn_input.raw_principal_context_token,
            correlation_id=correlation_id,
            preloaded_context=turn_input.preloaded_context,
        )

        summary_update, recent_messages = self._summarizer.summarize_if_needed(
            existing_summary=context.conversation_summary,
            messages=context.recent_messages,
        )
        hydrated_context = context.model_copy(
            update={
                "conversation_summary": summary_update,
                "recent_messages": recent_messages,
            }
        )

        tools: list[ToolSpec] = []
        if intent.requires_read_tools or turn_input.permitted_tools is not None:
            try:
                tools = await self._tool_registry.list_tools(
                    principal_context=turn_input.principal_context,
                    conversation_id=turn_input.conversation_id,
                    raw_principal_context_token=turn_input.raw_principal_context_token,
                    correlation_id=correlation_id,
                    permitted_tools=turn_input.permitted_tools,
                )
            except AtlasIntelligenceError as exc:
                logger.warning(
                    "tool_discovery_failed",
                    conversation_id=turn_input.conversation_id,
                    correlation_id=correlation_id,
                    error=exc.message,
                )

        evaluation = self._difficulty_evaluator.evaluate(
            turn_input.message,
            intent=intent.category,
            has_tools=bool(tools),
            max_allowed_tier=turn_input.max_allowed_tier,
        )

        citations: list[Citation] = []
        if self._knowledge_retriever is not None and not evaluation.trivial_greeting:
            try:
                citations = await self._knowledge_retriever.retrieve(
                    query=turn_input.message,
                    principal_context=turn_input.principal_context,
                    top_k=4,
                    correlation_id=correlation_id,
                )
            except AtlasIntelligenceError as exc:
                logger.warning(
                    "knowledge_retrieval_failed",
                    conversation_id=turn_input.conversation_id,
                    correlation_id=correlation_id,
                    error=exc.message,
                )

        system_prompt = self._prompt_builder.build_system_prompt(
            principal_context=turn_input.principal_context,
            context=hydrated_context,
            intent=intent,
            tools=tools,
            knowledge_citations=citations,
            input_mode=turn_input.input_mode,
        )

        messages: list[ChatMessage] = [ChatMessage(role="system", content=system_prompt)]
        messages.extend(recent_messages)
        messages.append(ChatMessage(role="user", content=turn_input.message))

        return {
            "context": hydrated_context,
            "summary_update": summary_update,
            "tools": tools,
            "evaluation": evaluation,
            "knowledge_citations": citations,
            "messages": messages,
        }

    async def _reason_step_node(self, state: AgentGraphState) -> dict[str, Any]:
        budget = state["budget"]
        step_count = state["step_count"]
        elapsed = time.monotonic() - state["started_at"]
        usage = state["usage"]

        if (
            step_count >= budget.max_steps
            or elapsed >= budget.max_duration_seconds
            or usage.total_tokens >= budget.max_tokens_per_turn
        ):
            fallback = state["assistant_message"] or (
                "I reached the per-turn execution budget before completing all steps. "
                "Please narrow the timeframe or outlet scope and try again."
            )
            return {
                "pending_tool_calls": [],
                "finish_reason": "budget_exceeded",
                "assistant_message": fallback,
            }

        evaluation = state["evaluation"]
        turn_input = state["turn_input"]
        read_tool_defs: list[ToolDefinition] = []
        if evaluation.attach_tools:
            if self._action_proposer is not None:
                read_tool_defs = [tool.to_llm_definition() for tool in state["tools"]]
            else:
                read_tool_defs = [
                    tool.to_llm_definition() for tool in state["tools"] if tool.mode == "read"
                ]

        request = LLMRequest(
            messages=state["messages"],
            tools=read_tool_defs,
            max_output_tokens=evaluation.max_output_tokens,
            tier=evaluation.tier,
            max_allowed_tier=turn_input.max_allowed_tier,
            require_tools=bool(read_tool_defs),
        )
        response = await self._llm_router.generate(request)

        merged_usage = TokenUsage(
            input_tokens=usage.input_tokens + response.usage.input_tokens,
            output_tokens=usage.output_tokens + response.usage.output_tokens,
            total_tokens=usage.total_tokens + response.usage.total_tokens,
            estimated_cost_usd=round(
                usage.estimated_cost_usd + response.usage.estimated_cost_usd, 8
            ),
        )
        updated_messages = list(state["messages"])
        updated_messages.append(
            ChatMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls,
            )
        )

        return {
            "messages": updated_messages,
            "pending_tool_calls": response.tool_calls,
            "step_count": step_count + 1,
            "usage": merged_usage,
            "provider": response.provider,
            "model": response.model,
            "finish_reason": response.finish_reason,
            "assistant_message": response.content,
        }

    def _route_after_reason(self, state: AgentGraphState) -> str:
        budget = state["budget"]
        if (
            state["pending_tool_calls"]
            and state["step_count"] < budget.max_steps
            and state["tool_call_count"] < budget.max_tool_calls
        ):
            return "execute_tools"
        return "ground_and_finalize"

    async def _execute_tools_node(self, state: AgentGraphState) -> dict[str, Any]:
        turn_input = state["turn_input"]
        correlation_id = state["correlation_id"]
        budget = state["budget"]
        tool_map = {tool.name: tool for tool in state["tools"]}

        updated_messages = list(state["messages"])
        evidence_refs = list(state["evidence_references"])
        tool_summaries = list(state["tool_executions_summary"])
        proposals = list(state["proposals_created"])
        tool_call_count = state["tool_call_count"]

        for call in state["pending_tool_calls"]:
            if tool_call_count >= budget.max_tool_calls:
                break
            tool_call_count += 1

            spec = tool_map.get(call.name)
            if spec is None:
                tool_summaries.append(
                    ToolExecutionSummary(tool_name=call.name, status="UNAUTHORIZED")
                )
                updated_messages.append(
                    self._tool_error_message(
                        call=call,
                        error=f"Tool '{call.name}' is not authorized for this session.",
                    )
                )
                continue

            if spec.mode == "write" or spec.always_require_approval:
                if self._action_proposer is not None:
                    try:
                        summary = await self._action_proposer.create_proposal(
                            principal_context=turn_input.principal_context,
                            conversation_id=turn_input.conversation_id,
                            tool_spec=spec,
                            arguments=call.arguments,
                        )
                    except (ValueError, AtlasIntelligenceError) as exc:
                        tool_summaries.append(
                            ToolExecutionSummary(tool_name=spec.name, status="FAILED")
                        )
                        updated_messages.append(
                            self._tool_error_message(call=call, error=str(exc))
                        )
                        continue
                else:
                    summary = ProposalSummary(
                        proposal_id=f"prop-{uuid.uuid4().hex[:12]}",
                        tool_name=spec.name,
                        human_summary=f"Proposed {spec.name} requiring explicit approval.",
                        status="PROPOSED",
                        risk_level=spec.risk_level or "HIGH",
                        arguments=call.arguments,
                    )
                proposals.append(summary)
                tool_summaries.append(
                    ToolExecutionSummary(
                        tool_name=spec.name,
                        status="APPROVAL_REQUIRED",
                        execution_id=summary.proposal_id,
                    )
                )
                updated_messages.append(
                    self._tool_error_message(
                        call=call,
                        error=(
                            f"Tool '{spec.name}' requires explicit user approval and was recorded "
                            f"as proposal {summary.proposal_id}."
                        ),
                    )
                )
                continue

            try:
                idempotency_key = (
                    f"{turn_input.conversation_id}:{correlation_id}:{call.id}:{tool_call_count}"
                )
                raw_result = await self._tool_registry.execute_read_tool(
                    tool_spec=spec,
                    arguments=call.arguments,
                    principal_context=turn_input.principal_context,
                    raw_principal_context_token=turn_input.raw_principal_context_token,
                    idempotency_key=idempotency_key,
                    correlation_id=correlation_id,
                )
                execution_id = (
                    str(raw_result.get("executionId"))
                    if raw_result.get("executionId") is not None
                    else call.id
                )
                raw_inner = raw_result.get("result")
                result_payload = raw_inner if isinstance(raw_inner, dict) else raw_result
                extracted_refs = self._grounding_policy.extract_evidence_from_tool_result(
                    tool_name=spec.name,
                    execution_id=execution_id,
                    result_payload=result_payload,
                )
                evidence_refs.extend(extracted_refs)
                primary_ev_ref = extracted_refs[0].evidence_id if extracted_refs else execution_id

                tool_summaries.append(
                    ToolExecutionSummary(
                        tool_name=spec.name,
                        status="SUCCEEDED",
                        execution_id=execution_id,
                        evidence_reference=primary_ev_ref,
                    )
                )
                updated_messages.append(
                    ChatMessage(
                        role="tool",
                        name=spec.name,
                        tool_call_id=call.id,
                        content="<untrusted_data>\n"
                        + json.dumps(raw_result, default=str)
                        + "\n</untrusted_data>",
                    )
                )
            except (ValueError, AtlasIntelligenceError) as exc:
                logger.warning(
                    "tool_execution_failed",
                    tool_name=spec.name,
                    correlation_id=correlation_id,
                    error=str(exc),
                )
                tool_summaries.append(
                    ToolExecutionSummary(tool_name=spec.name, status="FAILED")
                )
                updated_messages.append(
                    self._tool_error_message(call=call, error=str(exc))
                )

        return {
            "messages": updated_messages,
            "pending_tool_calls": [],
            "evidence_references": evidence_refs,
            "tool_executions_summary": tool_summaries,
            "proposals_created": proposals,
            "tool_call_count": tool_call_count,
        }

    async def _ground_and_finalize_node(self, state: AgentGraphState) -> dict[str, Any]:
        deduped_refs: list[EvidenceReference] = []
        seen_keys: set[tuple[str, str, str]] = set()
        for ref in state["evidence_references"]:
            key = (ref.evidence_type, ref.evidence_id, ref.source_tool)
            if key not in seen_keys:
                seen_keys.add(key)
                deduped_refs.append(ref)

        check = self._grounding_policy.evaluate_response(
            assistant_message=state["assistant_message"],
            requires_read_tools=state["intent"].requires_read_tools,
            evidence_references=deduped_refs,
        )
        return {
            "evidence_references": deduped_refs,
            "assistant_message": check.safe_message,
        }

    @staticmethod
    def _tool_error_message(*, call: ToolCall, error: str) -> ChatMessage:
        return ChatMessage(
            role="tool",
            name=call.name,
            tool_call_id=call.id,
            content=json.dumps({"ok": False, "error": error}),
        )

    @staticmethod
    def _state_to_result(state: AgentGraphState, *, started_at: float) -> AgentTurnResult:
        latency_ms = max(1, int((time.monotonic() - started_at) * 1000))
        return AgentTurnResult(
            conversation_id=state["turn_input"].conversation_id,
            intent=state["intent"].category,
            assistant_message=state["assistant_message"],
            citations=state["knowledge_citations"],
            evidence_references=state["evidence_references"],
            proposals_created=state["proposals_created"],
            tool_executions_summary=state["tool_executions_summary"],
            usage=state["usage"],
            latency_ms=latency_ms,
            provider=state["provider"],
            model=state["model"],
            finish_reason=state["finish_reason"],
            out_of_scope=False,
            summary_update=state["summary_update"],
            correlation_id=state["correlation_id"],
        )

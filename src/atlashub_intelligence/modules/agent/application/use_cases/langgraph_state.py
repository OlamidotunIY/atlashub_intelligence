from typing import TypedDict

from atlashub_intelligence.modules.agent.domain.models import (
    AgentContext,
    AgentTurnInput,
    Citation,
    EvidenceReference,
    IntentClassification,
    PromptEvaluation,
    ProposalSummary,
    ToolExecutionSummary,
    ToolSpec,
    TurnBudget,
)
from atlashub_intelligence.shared.domain.models import ChatMessage, TokenUsage, ToolCall


class AgentGraphState(TypedDict):
    turn_input: AgentTurnInput
    correlation_id: str
    intent: IntentClassification
    evaluation: PromptEvaluation
    budget: TurnBudget
    started_at: float
    context: AgentContext
    summary_update: str | None
    tools: list[ToolSpec]
    knowledge_citations: list[Citation]
    messages: list[ChatMessage]
    pending_tool_calls: list[ToolCall]
    evidence_references: list[EvidenceReference]
    tool_executions_summary: list[ToolExecutionSummary]
    proposals_created: list[ProposalSummary]
    step_count: int
    tool_call_count: int
    usage: TokenUsage
    provider: str | None
    model: str | None
    finish_reason: str
    assistant_message: str

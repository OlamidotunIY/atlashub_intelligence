from pydantic import BaseModel, Field

from atlashub_intelligence.modules.agent.domain.models.citation import Citation
from atlashub_intelligence.modules.agent.domain.models.evidence_reference import EvidenceReference
from atlashub_intelligence.modules.agent.domain.models.proposal_summary import ProposalSummary
from atlashub_intelligence.modules.agent.domain.models.tool_execution_summary import (
    ToolExecutionSummary,
)
from atlashub_intelligence.shared.domain.models import TokenUsage


class AgentTurnResult(BaseModel):
    conversation_id: str
    intent: str = "BUSINESS_HEALTH"
    assistant_message: str
    citations: list[Citation] = Field(default_factory=list)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    proposals_created: list[ProposalSummary] = Field(default_factory=list)
    tool_executions_summary: list[ToolExecutionSummary] = Field(default_factory=list)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    latency_ms: int = 0
    provider: str | None = None
    model: str | None = None
    finish_reason: str = "stop"
    out_of_scope: bool = False
    summary_update: str | None = None
    correlation_id: str | None = None

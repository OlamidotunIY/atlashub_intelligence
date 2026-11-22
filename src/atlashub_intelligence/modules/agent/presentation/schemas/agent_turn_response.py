from pydantic import BaseModel, Field

from atlashub_intelligence.modules.agent.domain.models import AgentTurnResult
from atlashub_intelligence.modules.agent.presentation.schemas.citation_dto import CitationDto
from atlashub_intelligence.modules.agent.presentation.schemas.evidence_reference_dto import (
    EvidenceReferenceDto,
)
from atlashub_intelligence.modules.agent.presentation.schemas.proposal_summary_dto import (
    ProposalSummaryDto,
)
from atlashub_intelligence.modules.agent.presentation.schemas.tool_execution_summary_dto import (
    ToolExecutionSummaryDto,
)
from atlashub_intelligence.modules.agent.presentation.schemas.usage_summary_dto import (
    UsageSummaryDto,
)


class AgentTurnResponse(BaseModel):
    conversation_id: str
    intent: str
    assistant_message: str
    citations: list[CitationDto] = Field(default_factory=list)
    evidence_references: list[EvidenceReferenceDto] = Field(default_factory=list)
    proposals_created: list[ProposalSummaryDto] = Field(default_factory=list)
    tool_executions_summary: list[ToolExecutionSummaryDto] = Field(default_factory=list)
    usage: UsageSummaryDto = Field(default_factory=UsageSummaryDto)
    latency_ms: int = 0
    provider: str | None = None
    model: str | None = None
    finish_reason: str = "stop"
    out_of_scope: bool = False
    summary_update: str | None = None
    correlation_id: str | None = None

    @classmethod
    def from_domain(cls, result: AgentTurnResult) -> "AgentTurnResponse":
        return cls(
            conversation_id=result.conversation_id,
            intent=result.intent,
            assistant_message=result.assistant_message,
            citations=[CitationDto.model_validate(c.model_dump()) for c in result.citations],
            evidence_references=[
                EvidenceReferenceDto.model_validate(e.model_dump())
                for e in result.evidence_references
            ],
            proposals_created=[
                ProposalSummaryDto.model_validate(p.model_dump())
                for p in result.proposals_created
            ],
            tool_executions_summary=[
                ToolExecutionSummaryDto.model_validate(t.model_dump())
                for t in result.tool_executions_summary
            ],
            usage=UsageSummaryDto.model_validate(result.usage.model_dump()),
            latency_ms=result.latency_ms,
            provider=result.provider,
            model=result.model,
            finish_reason=result.finish_reason,
            out_of_scope=result.out_of_scope,
            summary_update=result.summary_update,
            correlation_id=result.correlation_id,
        )

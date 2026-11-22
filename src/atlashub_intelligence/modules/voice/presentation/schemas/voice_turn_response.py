from pydantic import BaseModel, Field

from atlashub_intelligence.modules.agent.presentation.schemas import (
    CitationDto,
    EvidenceReferenceDto,
    ProposalSummaryDto,
    ToolExecutionSummaryDto,
    UsageSummaryDto,
)
from atlashub_intelligence.modules.speaker_risk.domain.models import SpeakerRiskAssessment


class VoiceTurnResponse(BaseModel):
    conversation_id: str
    transcript: str
    stt_provider: str
    assistant_message: str
    speaker_risk: SpeakerRiskAssessment | None = None
    citations: list[CitationDto] = Field(default_factory=list)
    evidence_references: list[EvidenceReferenceDto] = Field(default_factory=list)
    proposals_created: list[ProposalSummaryDto] = Field(default_factory=list)
    tool_executions_summary: list[ToolExecutionSummaryDto] = Field(default_factory=list)
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    tts_provider: str | None = None
    usage: UsageSummaryDto = Field(default_factory=UsageSummaryDto)
    latency_ms: int = 0
    provider: str | None = None
    model: str | None = None
    finish_reason: str = "stop"
    out_of_scope: bool = False
    summary_update: str | None = None
    correlation_id: str | None = None

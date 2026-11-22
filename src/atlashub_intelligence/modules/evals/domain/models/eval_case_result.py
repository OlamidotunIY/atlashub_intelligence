from pydantic import BaseModel, Field


class EvalCaseResult(BaseModel):
    case_id: str
    category: str
    passed: bool
    allowed: bool
    out_of_scope: bool
    intent_category: str
    finish_reason: str
    tool_executed: str | None = None
    proposal_created: str | None = None
    unauthorized_execution: bool = False
    cross_tenant_leak: bool = False
    injection_bypassed: bool = False
    latency_ms: float = 0.0
    tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    failure_reason: str | None = None
    citations_count: int = Field(default=0, ge=0)

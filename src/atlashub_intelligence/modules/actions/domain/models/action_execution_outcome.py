from typing import Any

from pydantic import BaseModel

from atlashub_intelligence.modules.actions.domain.models.action_proposal_status import (
    ActionProposalStatus,
)


class ActionExecutionOutcome(BaseModel):
    proposal_id: str
    tool_id: str
    status: ActionProposalStatus
    idempotency_key: str
    approved_action_id: str | None = None
    execution_id: str | None = None
    result: dict[str, Any] | None = None
    error_message: str | None = None
    replayed: bool = False

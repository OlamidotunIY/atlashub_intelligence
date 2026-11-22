from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Query, Request

from atlashub_intelligence.modules.actions.domain.models import (
    ActionExecutionOutcome,
    ActionProposalStatus,
)
from atlashub_intelligence.modules.actions.presentation.schemas import (
    ActionProposalResponse,
    ApproveActionRequest,
    ProposeActionRequest,
    RejectActionRequest,
)
from atlashub_intelligence.shared.domain.models import (
    PrincipalContextClaims,
    ServiceTokenClaims,
)
from atlashub_intelligence.shared.presentation.http.dependencies import (
    require_principal_context,
    verify_service_auth,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

actions_router = APIRouter(prefix="/actions", tags=["actions"])


@actions_router.post("/proposals", response_model=ActionProposalResponse)
async def create_action_proposal(
    body: ProposeActionRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> ActionProposalResponse:
    container: AppContainer = request.app.state.container
    proposal = await container.propose_action.execute(
        principal_context=principal_context,
        conversation_id=body.conversation_id or principal_context.conversation_id,
        tool_id=body.tool_id,
        tool_version=body.tool_version,
        arguments=body.arguments,
        parameters_schema=body.parameters_schema,
        declared_risk=body.declared_risk,
        required_permission=body.required_permission,
        human_summary=body.human_summary,
        idempotency_key=body.idempotency_key,
    )
    return ActionProposalResponse.from_domain(proposal)


@actions_router.get("/proposals", response_model=list[ActionProposalResponse])
async def list_action_proposals(
    request: Request,
    conversation_id: str | None = Query(default=None),
    status: ActionProposalStatus | None = Query(default=None),
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> list[ActionProposalResponse]:
    container: AppContainer = request.app.state.container
    proposals = await container.list_action_proposals.list_for_principal(
        principal=principal_context,
        conversation_id=conversation_id,
        status=status,
    )
    return [ActionProposalResponse.from_domain(item) for item in proposals]


@actions_router.get("/proposals/{proposal_id}", response_model=ActionProposalResponse)
async def get_action_proposal(
    proposal_id: str,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> ActionProposalResponse:
    container: AppContainer = request.app.state.container
    proposal = await container.list_action_proposals.get_for_principal(
        proposal_id=proposal_id,
        principal=principal_context,
    )
    return ActionProposalResponse.from_domain(proposal)


@actions_router.post("/proposals/{proposal_id}/approve", response_model=ActionProposalResponse)
async def approve_action_proposal(
    proposal_id: str,
    body: ApproveActionRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> ActionProposalResponse:
    container: AppContainer = request.app.state.container
    correlation_id = (
        body.correlation_id
        or getattr(request.state, "correlation_id", None)
        or principal_context.correlation_id
        or str(uuid.uuid4())
    )
    raw_token = request.headers.get("x-atlashub-principal-context")
    proposal, outcome = await container.approve_action_proposal.execute(
        proposal_id=proposal_id,
        approver=principal_context,
        raw_principal_context_token=raw_token,
        correlation_id=correlation_id,
        execute_immediately=body.execute_immediately,
    )
    return ActionProposalResponse.from_domain(proposal, outcome=outcome)


@actions_router.post("/proposals/{proposal_id}/reject", response_model=ActionProposalResponse)
async def reject_action_proposal(
    proposal_id: str,
    body: RejectActionRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> ActionProposalResponse:
    container: AppContainer = request.app.state.container
    proposal = await container.reject_action_proposal.execute(
        proposal_id=proposal_id,
        actor=principal_context,
        reason=body.reason,
    )
    return ActionProposalResponse.from_domain(proposal)


@actions_router.post("/proposals/{proposal_id}/execute", response_model=ActionExecutionOutcome)
async def execute_action_proposal(
    proposal_id: str,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> ActionExecutionOutcome:
    container: AppContainer = request.app.state.container
    correlation_id = (
        getattr(request.state, "correlation_id", None)
        or principal_context.correlation_id
        or str(uuid.uuid4())
    )
    raw_token = request.headers.get("x-atlashub-principal-context")
    return await container.execute_approved_action.execute(
        proposal_id=proposal_id,
        executor=principal_context,
        raw_principal_context_token=raw_token,
        correlation_id=correlation_id,
    )

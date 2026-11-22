from datetime import UTC, datetime

from atlashub_intelligence.modules.actions.domain.models import ActionExecutionOutcome
from atlashub_intelligence.modules.actions.domain.policies import ApprovalGatePolicy
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.shared.domain.errors import (
    AtlasIntelligenceError,
    AuthenticationError,
    AuthorizationError,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort


class ExecuteApprovedActionUseCase:
    """Executes an explicitly approved ActionProposal once via Java gateway with idempotency."""

    def __init__(
        self,
        *,
        store: ActionProposalStorePort,
        backend_client: AtlasBackendPort,
        gate_policy: ApprovalGatePolicy | None = None,
    ) -> None:
        self._store = store
        self._backend_client = backend_client
        self._gate_policy = gate_policy or ApprovalGatePolicy()

    async def execute(
        self,
        *,
        proposal_id: str,
        executor: PrincipalContextClaims,
        raw_principal_context_token: str | None,
        correlation_id: str,
    ) -> ActionExecutionOutcome:
        proposal = await self._store.get_by_id(proposal_id=proposal_id)
        if proposal is None:
            raise AuthorizationError(f"Action proposal '{proposal_id}' was not found.")

        self._gate_policy.validate_ready_for_execution(proposal=proposal, executor=executor)

        if proposal.status == "COMPLETED":
            return ActionExecutionOutcome(
                proposal_id=proposal.proposal_id,
                tool_id=proposal.tool_id,
                status=proposal.status,
                idempotency_key=proposal.idempotency_key,
                approved_action_id=proposal.approved_action_id,
                execution_id=proposal.execution_id,
                result=proposal.execution_result,
                replayed=True,
            )

        if not raw_principal_context_token:
            raise AuthenticationError(
                "Missing delegated principal context token for approved tool execution."
            )

        submitted = proposal.model_copy(
            update={"status": "SUBMITTED", "updated_at": datetime.now(UTC)}
        )
        await self._store.save(submitted)

        try:
            raw_res = await self._backend_client.execute_authorized_tool(
                principal_context_token=raw_principal_context_token,
                tool_id=submitted.tool_id,
                tool_version=submitted.tool_version,
                arguments=submitted.arguments,
                idempotency_key=submitted.idempotency_key,
                correlation_id=correlation_id,
                approved_action_id=submitted.approved_action_id,
            )
            execution_id = (
                str(raw_res.get("executionId"))
                if raw_res.get("executionId") is not None
                else submitted.approved_action_id
            )
            inner = raw_res.get("result")
            result_dict = inner if isinstance(inner, dict) else raw_res
            completed = submitted.model_copy(
                update={
                    "status": "COMPLETED",
                    "execution_id": execution_id,
                    "execution_result": result_dict,
                    "updated_at": datetime.now(UTC),
                }
            )
            await self._store.save(completed)
            return ActionExecutionOutcome(
                proposal_id=completed.proposal_id,
                tool_id=completed.tool_id,
                status=completed.status,
                idempotency_key=completed.idempotency_key,
                approved_action_id=completed.approved_action_id,
                execution_id=completed.execution_id,
                result=completed.execution_result,
                replayed=False,
            )
        except AtlasIntelligenceError as exc:
            failed = submitted.model_copy(
                update={
                    "status": "FAILED",
                    "error_message": exc.message,
                    "updated_at": datetime.now(UTC),
                }
            )
            await self._store.save(failed)
            return ActionExecutionOutcome(
                proposal_id=failed.proposal_id,
                tool_id=failed.tool_id,
                status=failed.status,
                idempotency_key=failed.idempotency_key,
                approved_action_id=failed.approved_action_id,
                error_message=exc.message,
            )

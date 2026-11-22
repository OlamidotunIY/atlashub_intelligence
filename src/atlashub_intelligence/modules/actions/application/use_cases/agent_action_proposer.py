from typing import Any

from atlashub_intelligence.modules.agent.domain.models import ProposalSummary, ToolSpec
from atlashub_intelligence.modules.agent.domain.ports import ActionProposerPort
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims

from .propose_action import ProposeActionUseCase


class AgentActionProposerAdapter(ActionProposerPort):
    """Bridges LangGraph write-tool interception into persisted ActionProposal records."""

    def __init__(self, *, propose_use_case: ProposeActionUseCase) -> None:
        self._propose_use_case = propose_use_case

    async def create_proposal(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        human_summary: str | None = None,
    ) -> ProposalSummary:
        proposal = await self._propose_use_case.execute(
            principal_context=principal_context,
            conversation_id=conversation_id,
            tool_id=tool_spec.name,
            tool_version=tool_spec.version,
            arguments=arguments,
            parameters_schema=tool_spec.parameters_schema or None,
            declared_risk=tool_spec.risk_level,
            required_permission=tool_spec.required_permission,
            human_summary=human_summary,
        )
        return ProposalSummary(
            proposal_id=proposal.proposal_id,
            tool_name=proposal.tool_id,
            human_summary=proposal.human_summary,
            status=proposal.status,
            risk_level=proposal.risk_tier,
            arguments=proposal.arguments,
        )

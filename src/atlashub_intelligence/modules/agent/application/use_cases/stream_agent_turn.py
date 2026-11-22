from collections.abc import AsyncIterator

from atlashub_intelligence.modules.agent.application.use_cases.run_agent_turn import (
    RunAgentTurnUseCase,
)
from atlashub_intelligence.modules.agent.domain.models import (
    AgentStreamEvent,
    AgentTurnInput,
    AgentTurnResult,
)


class StreamAgentTurnUseCase:
    """Streams an Atlas Intelligence turn as structured SSE AgentStreamEvents."""

    def __init__(self, *, run_turn_use_case: RunAgentTurnUseCase) -> None:
        self._run_turn = run_turn_use_case

    async def execute(self, turn_input: AgentTurnInput) -> AsyncIterator[AgentStreamEvent]:
        yield AgentStreamEvent(
            event="status",
            data={"phase": "preflight", "conversation_id": turn_input.conversation_id},
        )

        result: AgentTurnResult = await self._run_turn.execute(turn_input)

        yield AgentStreamEvent(
            event="status",
            data={
                "phase": "intent_classified",
                "intent": result.intent,
                "out_of_scope": result.out_of_scope,
            },
        )

        for tool_summary in result.tool_executions_summary:
            yield AgentStreamEvent(
                event="tool",
                data=tool_summary.model_dump(mode="json"),
            )

        for proposal in result.proposals_created:
            yield AgentStreamEvent(
                event="proposal",
                data=proposal.model_dump(mode="json"),
            )

        for chunk in self._chunk_text(result.assistant_message):
            yield AgentStreamEvent(event="delta", data={"text": chunk})

        yield AgentStreamEvent(
            event="done",
            data=result.model_dump(mode="json"),
        )

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 80) -> list[str]:
        if not text:
            return [""]
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

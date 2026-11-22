from abc import ABC, abstractmethod

from atlashub_intelligence.modules.agent.domain.models import (
    AgentContext,
    Citation,
    IntentClassification,
    ToolSpec,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class SystemPromptBuilderPort(ABC):
    """Builds grounded, role-aware system prompts for Atlas Intelligence."""

    @abstractmethod
    def build_system_prompt(
        self,
        *,
        principal_context: PrincipalContextClaims,
        context: AgentContext,
        intent: IntentClassification,
        tools: list[ToolSpec],
        knowledge_citations: list[Citation] | None = None,
        input_mode: str = "text",
    ) -> str:
        raise NotImplementedError

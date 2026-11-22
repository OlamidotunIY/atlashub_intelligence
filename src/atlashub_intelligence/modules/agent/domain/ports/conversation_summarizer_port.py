from abc import ABC, abstractmethod

from atlashub_intelligence.shared.domain.models import ChatMessage


class ConversationSummarizerPort(ABC):
    """Condenses older turns into a rolling summary to stay within context budgets."""

    @abstractmethod
    def summarize_if_needed(
        self,
        *,
        existing_summary: str | None,
        messages: list[ChatMessage],
        max_recent_messages: int = 8,
    ) -> tuple[str | None, list[ChatMessage]]:
        raise NotImplementedError

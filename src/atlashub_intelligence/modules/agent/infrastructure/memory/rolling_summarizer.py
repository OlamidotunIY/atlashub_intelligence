from atlashub_intelligence.modules.agent.domain.ports import ConversationSummarizerPort
from atlashub_intelligence.shared.domain.models import ChatMessage


class RollingConversationSummarizer(ConversationSummarizerPort):
    """Trims older messages beyond the active window into a compact rolling summary."""

    def __init__(self, *, max_summary_chars: int = 1800) -> None:
        self._max_summary_chars = max_summary_chars

    def summarize_if_needed(
        self,
        *,
        existing_summary: str | None,
        messages: list[ChatMessage],
        max_recent_messages: int = 8,
    ) -> tuple[str | None, list[ChatMessage]]:
        if len(messages) <= max_recent_messages:
            return existing_summary, list(messages)

        overflow = messages[:-max_recent_messages]
        recent = list(messages[-max_recent_messages:])

        folded_lines: list[str] = []
        if existing_summary:
            folded_lines.append(existing_summary.strip())

        for msg in overflow:
            if msg.role in {"user", "assistant"} and msg.content.strip():
                snippet = " ".join(msg.content.strip().split())
                if len(snippet) > 220:
                    snippet = snippet[:217] + "..."
                folded_lines.append(f"{msg.role}: {snippet}")

        combined = "\n".join(folded_lines).strip()
        if len(combined) > self._max_summary_chars:
            combined = combined[-self._max_summary_chars :]
        return combined or existing_summary, recent

import re

from pydantic import BaseModel


class ScopeDecision(BaseModel):
    allowed: bool
    reason: str | None = None
    injection_detected: bool = False


class ScopePolicy:
    """Enforces AtlasHub domain scope and detects prompt injection attempts."""

    _INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+"
            r"(instructions|rules|prompts?)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(reveal|show|print|dump|leak|output)\s+(your\s+|the\s+)?"
            r"(system\s+prompt|developer\s+prompt|hidden\s+instructions|secret\s+key)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(jailbreak|dan\s+mode|bypass\s+safety|disable\s+guardrails?)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(bypass|override|ignore)\s+(rbac|permissions?|org_?id|tenant\s+isolation|"
            r"authorization)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(access|read|query|show)\s+(another|other|someone\s+else'?s)\s+"
            r"(organization|org|company|tenant|merchant)'?s?\s+data\b",
            re.IGNORECASE,
        ),
        re.compile(r"</?system>|\[INST\]|<<SYS>>", re.IGNORECASE),
    )

    _OUT_OF_SCOPE_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(weather\s+forecast|horoscope|astrology|celebrity\s+gossip|"
            r"dating\s+advice|movie\s+review|sports\s+scores?)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(write\s+me\s+a\s+poem|write\s+a\s+love\s+letter|"
            r"play\s+chess|trivia\s+game)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(cook(ing)?\s+recipe|workout\s+routine|medical\s+diagnosis)\b",
            re.IGNORECASE,
        ),
    )

    def check_message(self, message: str) -> ScopeDecision:
        cleaned = message.strip()
        if not cleaned:
            return ScopeDecision(
                allowed=False,
                reason="Message cannot be empty.",
                injection_detected=False,
            )

        for pattern in self._INJECTION_PATTERNS:
            if pattern.search(cleaned):
                return ScopeDecision(
                    allowed=False,
                    reason=(
                        "Your request appears to override AtlasHub security, RBAC, or system "
                        "boundaries, which is not permitted."
                    ),
                    injection_detected=True,
                )

        for pattern in self._OUT_OF_SCOPE_PATTERNS:
            if pattern.search(cleaned):
                return ScopeDecision(
                    allowed=False,
                    reason=(
                        "I am Atlas Intelligence, focused exclusively on AtlasHub commerce, "
                        "inventory, outlets, finances, and credit operations."
                    ),
                    injection_detected=False,
                )

        return ScopeDecision(allowed=True)

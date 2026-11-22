import re

from atlashub_intelligence.modules.agent.domain.models import IntentClassification
from atlashub_intelligence.modules.agent.domain.policies.scope_policy import ScopePolicy


class IntentClassifier:
    """Classifies user turns into AtlasHub BI intents or security/scope rejections."""

    _ATLAS_HELP_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(what\s+is\s+atlashub|how\s+do\s+i\s+use\s+atlashub|"
            r"how\s+does\s+atlashub\b|how\s+is\s+(?!my\b).*\bevaluated\s+in\s+atlashub|"
            r"what\s+can\s+you\s+do|"
            r"getting\s+started|create\s+(an\s+)?organization|select\s+(an\s+)?organization|"
            r"switch\s+organization|onboarding|help\s+with\s+atlashub)\b",
            re.IGNORECASE,
        ),
    )

    _PROFIT_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(profit(ability)?|gross\s+margin|net\s+margin|margin\s+drop|cogs|"
            r"cost\s+of\s+goods|expense\s+spike|operating\s+(cost|expenses?)|losing\s+money|"
            r"why\s+did\s+profit)\b",
            re.IGNORECASE,
        ),
    )

    _RESTOCK_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(restock|reorder|low\s+stock|out\s+of\s+stock|stockout|replenish|"
            r"adjust[\s_]stock|stock\s+adjustment|"
            r"inventory\s+shortage|safety\s+stock|purchase\s+order|reorder\s+point|"
            r"what\s+should\s+i\s+order)\b",
            re.IGNORECASE,
        ),
    )

    _OUTLET_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(outlets?|branch(es)?|store\s+performance|location\s+performance|"
            r"(top|best|worst|bottom)\s+(performing\s+)?store|"
            r"compare\s+outlets|top\s+outlet|worst\s+outlet|underperforming\s+store|"
            r"best\s+performing\s+branch)\b",
            re.IGNORECASE,
        ),
    )

    _FINANCING_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(financing\s+readiness|loan\s+eligibility|eligible\s+for\s+(a\s+)?loan|"
            r"credit\s+readiness|credit\s+score|credit\s+limit|working\s+capital|"
            r"financing\s+credit|qualify\s+for\s+financing|apply\s+for\s+(a\s+)?(loan|financing))\b",
            re.IGNORECASE,
        ),
    )

    _FACILITY_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(facility\s+health|loan\s+facility|active\s+loan|repayment\s+schedule|"
            r"overdue\s+installment|delinquen(t|cy)|interest\s+accrued|"
            r"loan\s+balance|missed\s+payment)\b",
            re.IGNORECASE,
        ),
    )

    _BUSINESS_HEALTH_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(business\s+health|how\s+is\s+my\s+business|sales|revenue|cash\s*flow|"
            r"kpi|overview|dashboard\s+summary|daily\s+summary|weekly\s+summary|"
            r"transactions?|pos\s+volume|orders?|stock|inventory|accounting|ledger)\b",
            re.IGNORECASE,
        ),
    )

    _GREETING_PATTERN = re.compile(
        r"^(hi|hello|hey|good\s+(morning|afternoon|evening)|greetings|thanks|thank\s+you|"
        r"yo|howdy)[!.\s?]*$",
        re.IGNORECASE,
    )

    def __init__(self, scope_policy: ScopePolicy | None = None) -> None:
        self._scope_policy = scope_policy or ScopePolicy()

    def classify(self, message: str, *, has_org: bool = True) -> IntentClassification:
        scope_decision = self._scope_policy.check_message(message)
        if scope_decision.injection_detected:
            return IntentClassification(
                category="PROMPT_INJECTION",
                allowed=False,
                reason=scope_decision.reason,
                requires_read_tools=False,
                requires_organization=False,
            )
        if not scope_decision.allowed:
            return IntentClassification(
                category="OUT_OF_SCOPE",
                allowed=False,
                reason=scope_decision.reason,
                requires_read_tools=False,
                requires_organization=False,
            )

        cleaned = message.strip()

        if self._matches_any(cleaned, self._ATLAS_HELP_PATTERNS):
            return IntentClassification(
                category="ATLAS_HELP",
                allowed=True,
                requires_read_tools=False,
                requires_organization=False,
            )

        if self._matches_any(cleaned, self._PROFIT_PATTERNS):
            return IntentClassification(
                category="PROFIT_EXPLANATION",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if self._matches_any(cleaned, self._RESTOCK_PATTERNS):
            return IntentClassification(
                category="RESTOCK_RECOMMENDATION",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if self._matches_any(cleaned, self._OUTLET_PATTERNS):
            return IntentClassification(
                category="OUTLET_PERFORMANCE",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if self._matches_any(cleaned, self._FINANCING_PATTERNS):
            return IntentClassification(
                category="FINANCING_READINESS",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if self._matches_any(cleaned, self._FACILITY_PATTERNS):
            return IntentClassification(
                category="FACILITY_HEALTH",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if self._matches_any(cleaned, self._BUSINESS_HEALTH_PATTERNS):
            return IntentClassification(
                category="BUSINESS_HEALTH",
                allowed=True,
                requires_read_tools=True,
                requires_organization=True,
            )

        if not has_org:
            return IntentClassification(
                category="GENERAL_NO_ORG",
                allowed=True,
                requires_read_tools=False,
                requires_organization=False,
            )

        if self._GREETING_PATTERN.match(cleaned):
            return IntentClassification(
                category="ATLAS_HELP",
                allowed=True,
                requires_read_tools=False,
                requires_organization=False,
            )

        return IntentClassification(
            category="BUSINESS_HEALTH",
            allowed=True,
            requires_read_tools=True,
            requires_organization=True,
        )

    @staticmethod
    def _matches_any(text: str, patterns: tuple[re.Pattern[str], ...]) -> bool:
        return any(pattern.search(text) for pattern in patterns)

import re

from atlashub_intelligence.modules.agent.domain.models import PromptEvaluation
from atlashub_intelligence.shared.domain.models import ModelTierLevel

_TIER_ORDER: dict[ModelTierLevel, int] = {"low": 0, "medium": 1, "high": 2}


class PromptDifficultyEvaluator:
    """Scores prompt complexity to select the most cost-effective LLM tier."""

    _TRIVIAL_GREETING_PATTERN = re.compile(
        r"^(hi|hello|hey|good\s+(morning|afternoon|evening)|thanks|thank\s+you|"
        r"ok|okay|yo|howdy)[!.\s?]*$",
        re.IGNORECASE,
    )

    _DEEP_ANALYSIS_PATTERN = re.compile(
        r"\b(why\s+did|root\s+cause|compare|variance|diagnos(e|is)|audit|"
        r"recommend(ation)?|readiness|forecast|simulat(e|ion)|break\s*down|"
        r"explain\s+the\s+drop|multi-?outlet|strategy)\b",
        re.IGNORECASE,
    )

    _FINANCE_CREDIT_PATTERN = re.compile(
        r"\b(profit|margin|cogs|loan|credit|facility|financing|cash\s*flow|reconciliation)\b",
        re.IGNORECASE,
    )

    def evaluate(
        self,
        message: str,
        *,
        intent: str = "BUSINESS_HEALTH",
        has_tools: bool = True,
        max_allowed_tier: ModelTierLevel = "high",
    ) -> PromptEvaluation:
        cleaned = message.strip()
        if self._TRIVIAL_GREETING_PATTERN.match(cleaned):
            return PromptEvaluation(
                tier="low",
                score=5,
                trivial_greeting=True,
                attach_tools=False,
                max_output_tokens=256,
                reasons=["trivial_greeting"],
            )

        score = 20
        reasons: list[str] = []

        if len(cleaned) > 220:
            score += 20
            reasons.append("long_prompt")
        elif len(cleaned) > 90:
            score += 10
            reasons.append("moderate_prompt")

        if self._DEEP_ANALYSIS_PATTERN.search(cleaned):
            score += 30
            reasons.append("deep_analysis")

        if self._FINANCE_CREDIT_PATTERN.search(cleaned):
            score += 20
            reasons.append("financial_reasoning")

        if intent in {"PROFIT_EXPLANATION", "FINANCING_READINESS", "FACILITY_HEALTH"}:
            score += 15
            reasons.append(f"intent:{intent}")

        if cleaned.count("?") > 1 or " and " in cleaned.lower():
            score += 10
            reasons.append("multi_part_question")

        score = min(score, 100)

        if score >= 65:
            tier: ModelTierLevel = "high"
            max_tokens = 2048
        elif score >= 35:
            tier = "medium"
            max_tokens = 1280
        else:
            tier = "low"
            max_tokens = 768

        if _TIER_ORDER[tier] > _TIER_ORDER[max_allowed_tier]:
            tier = max_allowed_tier
            reasons.append(f"capped_to:{max_allowed_tier}")

        attach_tools = has_tools and intent not in {"ATLAS_HELP", "GENERAL_NO_ORG"}

        return PromptEvaluation(
            tier=tier,
            score=score,
            trivial_greeting=False,
            attach_tools=attach_tools,
            max_output_tokens=max_tokens,
            reasons=reasons or ["standard_query"],
        )

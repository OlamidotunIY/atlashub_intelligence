import json
from hashlib import sha256
from typing import Any

from atlashub_intelligence.modules.actions.domain.models import ActionRiskTier


class ActionRiskPolicy:
    """Classifies operational tools into risk tiers, maker-checker rules, and arg hashes."""

    _MAKER_CHECKER_KEYWORDS: tuple[str, ...] = (
        "payout",
        "transfer_funds",
        "refund",
        "payroll",
        "bank",
        "gl_post",
        "disburse",
        "settlement",
    )

    _HIGH_RISK_KEYWORDS: tuple[str, ...] = (
        "adjust_stock",
        "stock_transfer",
        "restock",
        "purchase_order",
        "create_outlet",
        "delete",
        "suspend",
        "freeze",
        "tax",
        *_MAKER_CHECKER_KEYWORDS,
    )

    def classify_risk(
        self,
        *,
        tool_id: str,
        declared_risk: str | None = None,
    ) -> tuple[ActionRiskTier, bool]:
        lowered_id = tool_id.lower()
        requires_maker_checker = any(kw in lowered_id for kw in self._MAKER_CHECKER_KEYWORDS)

        if declared_risk:
            norm = declared_risk.upper()
            if norm in {"CRITICAL", "HIGH", "HIGH_RISK"} or requires_maker_checker:
                return "HIGH_RISK", requires_maker_checker
            if norm in {"LOW", "LOW_RISK", "MEDIUM"}:
                return "LOW_RISK", requires_maker_checker

        if requires_maker_checker or any(kw in lowered_id for kw in self._HIGH_RISK_KEYWORDS):
            return "HIGH_RISK", requires_maker_checker

        if lowered_id.startswith("get_") or lowered_id.startswith("list_"):
            return "READ_ONLY", False

        return "LOW_RISK", False

    @staticmethod
    def hash_arguments(arguments: dict[str, Any]) -> str:
        canonical = json.dumps(arguments, sort_keys=True, separators=(",", ":"), default=str)
        return sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def derive_idempotency_key(
        *,
        org_id: str,
        conversation_id: str,
        tool_id: str,
        arguments_hash: str,
    ) -> str:
        return f"act:{org_id}:{conversation_id}:{tool_id}:{arguments_hash[:16]}"

from typing import Any

from atlashub_intelligence.modules.actions.domain.models import (
    ActionDryRunPreview,
    ActionRiskTier,
)


class DryRunPreviewBuilder:
    """Builds a deterministic pre-execution impact summary for proposed mutations."""

    def build_preview(
        self,
        *,
        tool_id: str,
        org_id: str,
        risk_tier: ActionRiskTier,
        requires_maker_checker: bool,
        arguments: dict[str, Any],
        human_summary: str | None = None,
    ) -> ActionDryRunPreview:
        affected_entities: list[str] = [f"organization:{org_id}"]
        for key in (
            "outletId",
            "outlet_id",
            "sku",
            "productId",
            "product_id",
            "supplierId",
            "supplier_id",
            "facilityId",
            "facility_id",
            "destinationOutletId",
            "sourceOutletId",
        ):
            val = arguments.get(key)
            if val is not None:
                affected_entities.append(f"{key}:{val}")

        warnings: list[str] = []
        if risk_tier == "HIGH_RISK":
            warnings.append(
                "High-risk operational mutation: requires explicit user confirmation before "
                "Java gateway execution."
            )
        if requires_maker_checker:
            warnings.append(
                "Maker-checker enforced: a second authorized user distinct from the proposer "
                "must approve this action."
            )

        summary = human_summary or (
            f"Dry-run preview for '{tool_id}' on organization {org_id} "
            f"with {len(arguments)} validated parameter(s)."
        )

        return ActionDryRunPreview(
            summary=summary,
            affected_entities=affected_entities,
            estimated_impact={"tool_id": tool_id, "parameters": dict(arguments)},
            warnings=warnings,
            reversible=risk_tier != "HIGH_RISK" and not requires_maker_checker,
            requires_step_up_auth=risk_tier == "HIGH_RISK",
        )

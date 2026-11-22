import re
from typing import Any

from pydantic import BaseModel, Field

from atlashub_intelligence.modules.agent.domain.models import EvidenceReference


class GroundingCheckResult(BaseModel):
    grounded: bool
    has_quantitative_claims: bool = False
    warnings: list[str] = Field(default_factory=list)
    safe_message: str


class EvidenceGroundingPolicy:
    """Verifies business claims are anchored to tool evidence and extracts EvidenceReference."""

    _QUANTITATIVE_METRIC_PATTERN = re.compile(
        r"(?:[$₦€£]\s*\d|\b(?:NGN|USD|EUR|GBP)\s*\d|\d+(?:\.\d+)?%|\b\d{1,3}(?:,\d{3})+\b)",
        re.IGNORECASE,
    )

    _UNGROUNDED_NOTICE = (
        "\n\n[Data Grounding Notice: Live organization metrics were not returned by an "
        "authorized AtlasHub read tool for parts of this answer. Please treat unverified "
        "figures cautiously and retry when relevant operational data is available.]"
    )

    def extract_evidence_from_tool_result(
        self,
        *,
        tool_name: str,
        execution_id: str | None,
        result_payload: dict[str, Any],
    ) -> list[EvidenceReference]:
        refs: list[EvidenceReference] = []
        raw_refs = result_payload.get("evidence_references") or result_payload.get(
            "evidenceReferences"
        )
        data_as_of = self._extract_as_of(result_payload)

        if isinstance(raw_refs, list):
            for entry in raw_refs:
                if isinstance(entry, dict):
                    ev_type = str(
                        entry.get("evidence_type")
                        or entry.get("evidenceType")
                        or tool_name
                    )
                    ev_id = str(
                        entry.get("evidence_id")
                        or entry.get("evidenceId")
                        or execution_id
                        or tool_name
                    )
                    ev_as_of = entry.get("data_as_of") or entry.get("dataAsOf") or data_as_of
                    refs.append(
                        EvidenceReference(
                            evidence_type=ev_type,
                            evidence_id=ev_id,
                            source_tool=tool_name,
                            data_as_of=str(ev_as_of) if ev_as_of is not None else None,
                        )
                    )

        if not refs:
            ev_id = str(
                result_payload.get("evidenceId")
                or result_payload.get("id")
                or execution_id
                or tool_name
            )
            refs.append(
                EvidenceReference(
                    evidence_type=str(result_payload.get("evidenceType") or tool_name),
                    evidence_id=ev_id,
                    source_tool=tool_name,
                    data_as_of=data_as_of,
                )
            )
        return refs

    def evaluate_response(
        self,
        *,
        assistant_message: str,
        requires_read_tools: bool,
        evidence_references: list[EvidenceReference],
    ) -> GroundingCheckResult:
        has_numbers = bool(self._QUANTITATIVE_METRIC_PATTERN.search(assistant_message))
        if requires_read_tools and has_numbers and not evidence_references:
            return GroundingCheckResult(
                grounded=False,
                has_quantitative_claims=True,
                warnings=[
                    "Quantitative business claims detected without supporting tool evidence."
                ],
                safe_message=assistant_message.rstrip() + self._UNGROUNDED_NOTICE,
            )

        return GroundingCheckResult(
            grounded=True,
            has_quantitative_claims=has_numbers,
            warnings=[],
            safe_message=assistant_message,
        )

    @staticmethod
    def _extract_as_of(payload: dict[str, Any]) -> str | None:
        for key in ("data_as_of", "dataAsOf", "as_of", "asOf", "generated_at", "generatedAt"):
            value = payload.get(key)
            if value is not None:
                return str(value)
        return None

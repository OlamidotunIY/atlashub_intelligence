import math
from datetime import UTC, datetime

from atlashub_intelligence.modules.forecasting.domain.models import (
    DriftEvaluationReport,
    ForecastModelType,
)


class ModelDriftPolicy:
    """Computes PSI drift score across binned feature proportions and flags drift."""

    def __init__(self, *, psi_threshold: float = 0.25) -> None:
        self._psi_threshold = psi_threshold

    def evaluate(
        self,
        *,
        model_type: ForecastModelType,
        version: str,
        baseline_distribution: list[float],
        current_distribution: list[float],
    ) -> DriftEvaluationReport:
        if not baseline_distribution or not current_distribution:
            return DriftEvaluationReport(
                model_type=model_type,
                version=version,
                psi_score=0.0,
                drift_detected=False,
                recommended_action="KEEP_ACTIVE",
                evaluated_at=datetime.now(UTC),
            )

        if len(baseline_distribution) != len(current_distribution):
            return DriftEvaluationReport(
                model_type=model_type,
                version=version,
                psi_score=1.0,
                drift_detected=True,
                recommended_action="FALLBACK_TO_DETERMINISTIC",
                evaluated_at=datetime.now(UTC),
            )

        eps = 1e-6
        b_total = sum(max(0.0, v) for v in baseline_distribution) or 1.0
        c_total = sum(max(0.0, v) for v in current_distribution) or 1.0

        psi = 0.0
        for b_raw, c_raw in zip(baseline_distribution, current_distribution, strict=True):
            b_pct = max(eps, max(0.0, b_raw) / b_total)
            c_pct = max(eps, max(0.0, c_raw) / c_total)
            psi += (c_pct - b_pct) * math.log(c_pct / b_pct)

        psi_rounded = round(max(0.0, psi), 6)
        drift = psi_rounded >= self._psi_threshold
        return DriftEvaluationReport(
            model_type=model_type,
            version=version,
            psi_score=psi_rounded,
            drift_detected=drift,
            recommended_action="FALLBACK_TO_DETERMINISTIC" if drift else "KEEP_ACTIVE",
            evaluated_at=datetime.now(UTC),
        )

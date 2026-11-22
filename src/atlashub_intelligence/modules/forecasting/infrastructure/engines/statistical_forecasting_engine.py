import math
from statistics import mean, pstdev

from atlashub_intelligence.modules.forecasting.domain.models import (
    AnomalyDetectionResult,
    BusinessFeatureSnapshot,
    DemandForecastResult,
    FinancingRiskResult,
    ModelRelease,
    RiskSignalLevel,
    TrendDetectionResult,
    TrendDirection,
)
from atlashub_intelligence.modules.forecasting.domain.ports import ForecastingEnginePort


class StatisticalForecastingEngine(ForecastingEnginePort):
    """Statistical inference engine with explicit deterministic fallbacks."""

    _NON_FRAUD_LIMITATION = (
        "Anomaly detection provides an operational risk signal only and never independently "
        "asserts fraud; human review and deterministic controls govern final decisions."
    )

    async def predict_demand(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        horizon_days: int,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> DemandForecastResult:
        series = [max(0.0, float(v)) for v in snapshot.daily_series if v is not None]
        if snapshot.completeness == "INSUFFICIENT_DATA" or len(series) < 3:
            limitations = list(reasons)
            if len(series) < 3:
                limitations.append(
                    "At least 3 daily observations are required for demand forecast."
                )
            return DemandForecastResult(
                snapshot_id=snapshot.snapshot_id,
                org_id=snapshot.org_id,
                model_version="fallback-moving-avg-1.0.0",
                used_fallback=True,
                horizon_days=horizon_days,
                point_prediction=0.0,
                lower_bound=0.0,
                upper_bound=0.0,
                confidence=0.1,
                data_as_of=snapshot.as_of,
                insufficient_data=True,
                limitations=limitations,
            )

        use_fallback = force_fallback or release is None
        version = (
            release.version
            if (release is not None and not use_fallback)
            else "fallback-moving-avg-1.0.0"
        )

        if use_fallback:
            window = series[-min(7, len(series)) :]
            daily_rate = mean(window)
            spread = pstdev(series) if len(series) > 1 else daily_rate * 0.25
            confidence = 0.45
        else:
            alpha = 0.35
            ewma = series[0]
            for val in series[1:]:
                ewma = alpha * val + (1.0 - alpha) * ewma
            daily_rate = ewma
            spread = pstdev(series) if len(series) > 1 else daily_rate * 0.15
            confidence = min(0.92, round(0.6 + min(len(series), 30) / 100.0, 2))

        point = round(daily_rate * horizon_days, 2)
        margin = round(1.64 * spread * math.sqrt(horizon_days), 2)
        lower = round(max(0.0, point - margin), 2)
        upper = round(point + margin, 2)

        return DemandForecastResult(
            snapshot_id=snapshot.snapshot_id,
            org_id=snapshot.org_id,
            model_version=version,
            used_fallback=use_fallback,
            horizon_days=horizon_days,
            point_prediction=point,
            lower_bound=lower,
            upper_bound=upper,
            confidence=confidence,
            data_as_of=snapshot.as_of,
            insufficient_data=False,
            limitations=list(reasons),
        )

    async def detect_trend(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> TrendDetectionResult:
        current_rev = self._float_metric(snapshot.metric_values, "currentRevenue")
        prior_rev = self._float_metric(snapshot.metric_values, "previousRevenue")

        if current_rev is None or prior_rev is None:
            series = [float(v) for v in snapshot.daily_series]
            if len(series) >= 6:
                mid = len(series) // 2
                prior_rev = mean(series[:mid])
                current_rev = mean(series[mid:])

        if (
            snapshot.completeness == "INSUFFICIENT_DATA"
            or current_rev is None
            or prior_rev is None
            or prior_rev <= 0.0
        ):
            return TrendDetectionResult(
                snapshot_id=snapshot.snapshot_id,
                org_id=snapshot.org_id,
                model_version="fallback-window-cmp-1.0.0",
                used_fallback=True,
                direction="INSUFFICIENT_DATA",
                percentage_change=0.0,
                material=False,
                confidence=0.1,
                data_as_of=snapshot.as_of,
                explanation="Insufficient baseline and current window metrics for trend analysis.",
                limitations=[
                    *reasons,
                    "Need positive previous and current period revenue metrics.",
                ],
            )

        pct_change = round(((current_rev - prior_rev) / prior_rev) * 100.0, 2)
        material = abs(pct_change) >= 5.0
        direction: TrendDirection = (
            "UP" if pct_change >= 2.0 else ("DOWN" if pct_change <= -2.0 else "FLAT")
        )
        use_fallback = force_fallback or release is None
        version = (
            release.version
            if (release is not None and not use_fallback)
            else "fallback-window-cmp-1.0.0"
        )
        confidence = 0.55 if use_fallback else 0.86

        return TrendDetectionResult(
            snapshot_id=snapshot.snapshot_id,
            org_id=snapshot.org_id,
            model_version=version,
            used_fallback=use_fallback,
            direction=direction,
            percentage_change=pct_change,
            material=material,
            confidence=confidence,
            data_as_of=snapshot.as_of,
            explanation=(
                f"Metric moved {direction} by {pct_change}% "
                f"({prior_rev:.2f} -> {current_rev:.2f})."
            ),
            limitations=list(reasons),
        )

    async def detect_anomaly(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> AnomalyDetectionResult:
        if snapshot.completeness == "INSUFFICIENT_DATA":
            return AnomalyDetectionResult(
                snapshot_id=snapshot.snapshot_id,
                org_id=snapshot.org_id,
                model_version="fallback-threshold-1.0.0",
                used_fallback=True,
                anomaly_score=0.0,
                is_anomalous=False,
                risk_signal="INSUFFICIENT_DATA",
                reasons=["Insufficient telemetry to score behaviour anomalies."],
                requires_human_review=False,
                data_as_of=snapshot.as_of,
                limitations=[*reasons, self._NON_FRAUD_LIMITATION],
            )

        detected_reasons: list[str] = []
        score = 0.05

        tx_amount = self._float_metric(snapshot.metric_values, "currentWithdrawalAmount") or 0.0
        baseline_mean = self._float_metric(snapshot.metric_values, "baselineWithdrawalMean") or 0.0
        baseline_std = self._float_metric(snapshot.metric_values, "baselineWithdrawalStd") or 0.0
        velocity_24h = self._float_metric(snapshot.metric_values, "beneficiaryCount24h") or 0.0
        chargeback_rate = self._float_metric(snapshot.metric_values, "chargebackRate") or 0.0

        use_fallback = force_fallback or release is None
        version = (
            release.version
            if (release is not None and not use_fallback)
            else "fallback-threshold-1.0.0"
        )

        if baseline_mean > 0.0 and tx_amount > 0.0:
            if not use_fallback and baseline_std > 0.0:
                z = (tx_amount - baseline_mean) / baseline_std
                if z >= 3.0:
                    score += 0.55
                    detected_reasons.append(f"Withdrawal amount z-score={z:.2f} exceeds 3.0.")
                elif z >= 2.0:
                    score += 0.30
                    detected_reasons.append(f"Withdrawal amount z-score={z:.2f} is elevated.")
            elif tx_amount >= baseline_mean * 2.5:
                score += 0.50
                detected_reasons.append("Withdrawal exceeds 2.5x deterministic baseline average.")

        if velocity_24h >= 5:
            score += 0.25
            detected_reasons.append(f"High 24h beneficiary churn ({int(velocity_24h)} recipients).")

        if chargeback_rate >= 0.03:
            score += 0.30
            detected_reasons.append(f"Elevated refund/chargeback rate ({chargeback_rate:.2%}).")

        score = round(min(1.0, score), 4)
        is_anomalous = score >= 0.35
        signal: RiskSignalLevel = (
            "HIGH_RISK" if score >= 0.70 else ("ELEVATED" if is_anomalous else "NORMAL")
        )

        return AnomalyDetectionResult(
            snapshot_id=snapshot.snapshot_id,
            org_id=snapshot.org_id,
            model_version=version,
            used_fallback=use_fallback,
            anomaly_score=score,
            is_anomalous=is_anomalous,
            risk_signal=signal,
            reasons=detected_reasons or ["Operating behaviour within historical baseline."],
            requires_human_review=True,
            data_as_of=snapshot.as_of,
            limitations=[*reasons, self._NON_FRAUD_LIMITATION],
        )

    async def predict_financing_risk(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        outcome_dataset_validated: bool,
        reasons: list[str],
    ) -> FinancingRiskResult:
        if snapshot.completeness == "INSUFFICIENT_DATA":
            return FinancingRiskResult(
                snapshot_id=snapshot.snapshot_id,
                org_id=snapshot.org_id,
                model_version="fallback-facility-rules-1.0.0",
                used_fallback=True,
                risk_score=0.0,
                risk_band="INSUFFICIENT_DATA",
                confidence=0.1,
                factors=["Insufficient financial history for risk evaluation."],
                outcome_dataset_validated=outcome_dataset_validated,
                data_as_of=snapshot.as_of,
                limitations=list(reasons),
            )

        use_fallback = force_fallback or release is None or not outcome_dataset_validated
        all_reasons = list(reasons)
        if not outcome_dataset_validated:
            all_reasons.append(
                "ML financing-risk model is gated until validated outcome datasets are certified; "
                "using deterministic facility health rules."
            )

        overdue_count = self._float_metric(snapshot.metric_values, "overdueInstallments") or 0.0
        debt_service_ratio = (
            self._float_metric(snapshot.metric_values, "debtServiceCoverageRatio") or 1.5
        )
        reconciled = bool(snapshot.metric_values.get("accountingReconciled", True))

        factors: list[str] = []
        risk = 0.12
        if overdue_count > 0:
            risk += 0.45
            factors.append(f"{int(overdue_count)} overdue facility installment(s).")
        if debt_service_ratio < 1.2:
            risk += 0.25
            factors.append(f"Low debt service coverage ratio ({debt_service_ratio:.2f}).")
        if not reconciled:
            risk += 0.15
            factors.append("Accounting books have unreconciled periods.")

        risk = round(min(1.0, risk), 4)
        band: RiskSignalLevel = (
            "HIGH_RISK" if risk >= 0.65 else ("ELEVATED" if risk >= 0.35 else "NORMAL")
        )
        version = (
            release.version
            if (release is not None and not use_fallback)
            else "fallback-facility-rules-1.0.0"
        )
        confidence = 0.55 if use_fallback else 0.84

        return FinancingRiskResult(
            snapshot_id=snapshot.snapshot_id,
            org_id=snapshot.org_id,
            model_version=version,
            used_fallback=use_fallback,
            risk_score=risk,
            risk_band=band,
            confidence=confidence,
            factors=factors or ["Healthy facility repayment and debt coverage indicators."],
            outcome_dataset_validated=outcome_dataset_validated,
            data_as_of=snapshot.as_of,
            limitations=all_reasons,
        )

    @staticmethod
    def _float_metric(metrics: dict[str, object], key: str) -> float | None:
        raw = metrics.get(key)
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return float(raw)
        if isinstance(raw, str):
            try:
                return float(raw.strip())
            except ValueError:
                return None
        return None

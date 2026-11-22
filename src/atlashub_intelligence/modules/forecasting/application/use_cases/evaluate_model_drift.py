from atlashub_intelligence.modules.forecasting.domain.models import (
    DriftEvaluationReport,
    ForecastModelType,
)
from atlashub_intelligence.modules.forecasting.domain.policies import ModelDriftPolicy
from atlashub_intelligence.modules.forecasting.domain.ports import ForecastModelRegistryPort


class EvaluateModelDriftUseCase:
    """Evaluates PSI feature drift and marks active model releases for fallback when drifted."""

    def __init__(
        self,
        *,
        registry: ForecastModelRegistryPort,
        drift_policy: ModelDriftPolicy | None = None,
    ) -> None:
        self._registry = registry
        self._drift_policy = drift_policy or ModelDriftPolicy()

    async def execute(
        self,
        *,
        model_type: ForecastModelType,
        baseline_distribution: list[float],
        current_distribution: list[float],
    ) -> DriftEvaluationReport:
        release = await self._registry.get_active_release(model_type)
        version = release.version if release is not None else "unregistered"
        report = self._drift_policy.evaluate(
            model_type=model_type,
            version=version,
            baseline_distribution=baseline_distribution,
            current_distribution=current_distribution,
        )
        if release is not None and report.drift_detected:
            await self._registry.mark_drift(
                model_type=model_type,
                version=release.version,
                drift_detected=True,
            )
        return report

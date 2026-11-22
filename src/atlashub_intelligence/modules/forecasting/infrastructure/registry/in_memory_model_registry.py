from atlashub_intelligence.modules.forecasting.domain.models import (
    DEFAULT_FEATURE_SCHEMA_HASH,
    DEFAULT_FEATURE_SCHEMA_VERSION,
    ForecastModelType,
    ModelRelease,
)
from atlashub_intelligence.modules.forecasting.domain.ports import ForecastModelRegistryPort


class InMemoryForecastModelRegistry(ForecastModelRegistryPort):
    """Stores approved forecasting model releases and tracks drift status."""

    def __init__(self, initial_releases: list[ModelRelease] | None = None) -> None:
        self._releases: dict[ForecastModelType, ModelRelease] = {}
        defaults = initial_releases or [
            ModelRelease(
                model_type="DEMAND_FORECAST",
                version="demand-ewma-1.0.0",
                feature_schema_version=DEFAULT_FEATURE_SCHEMA_VERSION,
                feature_schema_hash=DEFAULT_FEATURE_SCHEMA_HASH,
                validation_accuracy=0.88,
            ),
            ModelRelease(
                model_type="TREND_DETECTION",
                version="trend-win-1.0.0",
                feature_schema_version=DEFAULT_FEATURE_SCHEMA_VERSION,
                feature_schema_hash=DEFAULT_FEATURE_SCHEMA_HASH,
                validation_accuracy=0.90,
            ),
            ModelRelease(
                model_type="ANOMALY_DETECTION",
                version="anomaly-zscore-1.0.0",
                feature_schema_version=DEFAULT_FEATURE_SCHEMA_VERSION,
                feature_schema_hash=DEFAULT_FEATURE_SCHEMA_HASH,
                validation_accuracy=0.86,
            ),
            ModelRelease(
                model_type="RISK_PREDICTION",
                version="risk-logit-1.0.0",
                feature_schema_version=DEFAULT_FEATURE_SCHEMA_VERSION,
                feature_schema_hash=DEFAULT_FEATURE_SCHEMA_HASH,
                validation_accuracy=0.84,
            ),
        ]
        for release in defaults:
            self._releases[release.model_type] = release

    async def get_active_release(self, model_type: ForecastModelType) -> ModelRelease | None:
        return self._releases.get(model_type)

    async def save_release(self, release: ModelRelease) -> ModelRelease:
        self._releases[release.model_type] = release
        return release

    async def mark_drift(
        self,
        *,
        model_type: ForecastModelType,
        version: str,
        drift_detected: bool,
    ) -> ModelRelease | None:
        existing = self._releases.get(model_type)
        if existing is None or existing.version != version:
            return existing
        updated = existing.model_copy(
            update={"drift_detected": drift_detected, "fallback_only": drift_detected}
        )
        self._releases[model_type] = updated
        return updated

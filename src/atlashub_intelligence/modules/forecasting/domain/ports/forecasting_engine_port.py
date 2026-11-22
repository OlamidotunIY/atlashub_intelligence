from abc import ABC, abstractmethod

from atlashub_intelligence.modules.forecasting.domain.models import (
    AnomalyDetectionResult,
    BusinessFeatureSnapshot,
    DemandForecastResult,
    FinancingRiskResult,
    ModelRelease,
    TrendDetectionResult,
)


class ForecastingEnginePort(ABC):
    """Port executing versioned ML models or deterministic fallbacks on snapshots."""

    @abstractmethod
    async def predict_demand(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        horizon_days: int,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> DemandForecastResult:
        raise NotImplementedError

    @abstractmethod
    async def detect_trend(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> TrendDetectionResult:
        raise NotImplementedError

    @abstractmethod
    async def detect_anomaly(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        reasons: list[str],
    ) -> AnomalyDetectionResult:
        raise NotImplementedError

    @abstractmethod
    async def predict_financing_risk(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        release: ModelRelease | None,
        force_fallback: bool,
        outcome_dataset_validated: bool,
        reasons: list[str],
    ) -> FinancingRiskResult:
        raise NotImplementedError

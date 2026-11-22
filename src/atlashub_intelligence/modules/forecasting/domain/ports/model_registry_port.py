from abc import ABC, abstractmethod

from atlashub_intelligence.modules.forecasting.domain.models import (
    ForecastModelType,
    ModelRelease,
)


class ForecastModelRegistryPort(ABC):
    """Port managing approved forecasting/risk model releases and drift state."""

    @abstractmethod
    async def get_active_release(self, model_type: ForecastModelType) -> ModelRelease | None:
        raise NotImplementedError

    @abstractmethod
    async def save_release(self, release: ModelRelease) -> ModelRelease:
        raise NotImplementedError

    @abstractmethod
    async def mark_drift(
        self,
        *,
        model_type: ForecastModelType,
        version: str,
        drift_detected: bool,
    ) -> ModelRelease | None:
        raise NotImplementedError

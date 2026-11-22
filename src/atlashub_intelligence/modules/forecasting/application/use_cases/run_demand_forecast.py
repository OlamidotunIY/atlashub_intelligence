from atlashub_intelligence.modules.forecasting.domain.models import (
    BusinessFeatureSnapshot,
    DemandForecastResult,
)
from atlashub_intelligence.modules.forecasting.domain.policies import FeatureSchemaValidator
from atlashub_intelligence.modules.forecasting.domain.ports import (
    ForecastingEnginePort,
    ForecastModelRegistryPort,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class RunDemandForecastUseCase:
    """Runs tenant-validated demand forecasting with moving-average fallback."""

    def __init__(
        self,
        *,
        registry: ForecastModelRegistryPort,
        engine: ForecastingEnginePort,
        validator: FeatureSchemaValidator | None = None,
    ) -> None:
        self._registry = registry
        self._engine = engine
        self._validator = validator or FeatureSchemaValidator()

    async def execute(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        principal_context: PrincipalContextClaims,
        horizon_days: int = 14,
    ) -> DemandForecastResult:
        release = await self._registry.get_active_release("DEMAND_FORECAST")
        decision = self._validator.validate(
            snapshot=snapshot,
            principal_context=principal_context,
            release=release,
        )
        return await self._engine.predict_demand(
            snapshot=snapshot,
            horizon_days=horizon_days,
            release=release,
            force_fallback=decision.force_fallback,
            reasons=decision.reasons,
        )

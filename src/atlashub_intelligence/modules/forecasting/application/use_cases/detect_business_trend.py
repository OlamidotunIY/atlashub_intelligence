from atlashub_intelligence.modules.forecasting.domain.models import (
    BusinessFeatureSnapshot,
    TrendDetectionResult,
)
from atlashub_intelligence.modules.forecasting.domain.policies import FeatureSchemaValidator
from atlashub_intelligence.modules.forecasting.domain.ports import (
    ForecastingEnginePort,
    ForecastModelRegistryPort,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class DetectBusinessTrendUseCase:
    """Evaluates material revenue/margin trends with rule-based window fallback."""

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
    ) -> TrendDetectionResult:
        release = await self._registry.get_active_release("TREND_DETECTION")
        decision = self._validator.validate(
            snapshot=snapshot,
            principal_context=principal_context,
            release=release,
        )
        return await self._engine.detect_trend(
            snapshot=snapshot,
            release=release,
            force_fallback=decision.force_fallback,
            reasons=decision.reasons,
        )

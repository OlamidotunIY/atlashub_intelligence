from atlashub_intelligence.modules.forecasting.domain.models import (
    BusinessFeatureSnapshot,
    FinancingRiskResult,
)
from atlashub_intelligence.modules.forecasting.domain.policies import FeatureSchemaValidator
from atlashub_intelligence.modules.forecasting.domain.ports import (
    ForecastingEnginePort,
    ForecastModelRegistryPort,
)
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class PredictFinancingRiskUseCase:
    """Evaluates financing risk, gated on validated historical outcome datasets."""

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
        outcome_dataset_validated: bool = False,
    ) -> FinancingRiskResult:
        release = await self._registry.get_active_release("RISK_PREDICTION")
        decision = self._validator.validate(
            snapshot=snapshot,
            principal_context=principal_context,
            release=release,
        )
        return await self._engine.predict_financing_risk(
            snapshot=snapshot,
            release=release,
            force_fallback=decision.force_fallback,
            outcome_dataset_validated=outcome_dataset_validated,
            reasons=decision.reasons,
        )

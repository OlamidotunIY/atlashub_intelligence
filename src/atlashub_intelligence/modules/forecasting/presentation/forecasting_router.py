from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request

from atlashub_intelligence.modules.forecasting.domain.models import (
    AnomalyDetectionResult,
    DemandForecastResult,
    DriftEvaluationReport,
    FinancingRiskResult,
    TrendDetectionResult,
)
from atlashub_intelligence.modules.forecasting.presentation.schemas import (
    DemandForecastRequest,
    DriftCheckRequest,
    FinancingRiskRequest,
    SnapshotAnalysisRequest,
)
from atlashub_intelligence.shared.domain.models import (
    PrincipalContextClaims,
    ServiceTokenClaims,
)
from atlashub_intelligence.shared.presentation.http.dependencies import (
    require_principal_context,
    verify_service_auth,
)

if TYPE_CHECKING:
    from atlashub_intelligence.container import AppContainer

forecasting_router = APIRouter(prefix="/forecasting", tags=["forecasting"])


@forecasting_router.post("/demand", response_model=DemandForecastResult)
async def forecast_demand(
    body: DemandForecastRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> DemandForecastResult:
    container: AppContainer = request.app.state.container
    return await container.run_demand_forecast.execute(
        snapshot=body.snapshot,
        principal_context=principal_context,
        horizon_days=body.horizon_days,
    )


@forecasting_router.post("/trend", response_model=TrendDetectionResult)
async def detect_trend(
    body: SnapshotAnalysisRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> TrendDetectionResult:
    container: AppContainer = request.app.state.container
    return await container.detect_business_trend.execute(
        snapshot=body.snapshot,
        principal_context=principal_context,
    )


@forecasting_router.post("/anomalies", response_model=AnomalyDetectionResult)
async def detect_anomalies(
    body: SnapshotAnalysisRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> AnomalyDetectionResult:
    container: AppContainer = request.app.state.container
    return await container.detect_behaviour_anomaly.execute(
        snapshot=body.snapshot,
        principal_context=principal_context,
    )


@forecasting_router.post("/financing-risk", response_model=FinancingRiskResult)
async def predict_financing_risk(
    body: FinancingRiskRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
    principal_context: PrincipalContextClaims = Depends(require_principal_context),
) -> FinancingRiskResult:
    container: AppContainer = request.app.state.container
    return await container.predict_financing_risk.execute(
        snapshot=body.snapshot,
        principal_context=principal_context,
        outcome_dataset_validated=body.outcome_dataset_validated,
    )


@forecasting_router.post("/drift-check", response_model=DriftEvaluationReport)
async def check_model_drift(
    body: DriftCheckRequest,
    request: Request,
    _service_claims: ServiceTokenClaims = Depends(verify_service_auth),
) -> DriftEvaluationReport:
    container: AppContainer = request.app.state.container
    return await container.evaluate_model_drift.execute(
        model_type=body.model_type,
        baseline_distribution=body.baseline_distribution,
        current_distribution=body.current_distribution,
    )

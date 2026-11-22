from pydantic import BaseModel, Field

from atlashub_intelligence.modules.forecasting.domain.models import (
    BusinessFeatureSnapshot,
    ForecastModelType,
)


class DemandForecastRequest(BaseModel):
    snapshot: BusinessFeatureSnapshot
    horizon_days: int = Field(default=14, ge=1, le=90)


class SnapshotAnalysisRequest(BaseModel):
    snapshot: BusinessFeatureSnapshot


class FinancingRiskRequest(BaseModel):
    snapshot: BusinessFeatureSnapshot
    outcome_dataset_validated: bool = False


class DriftCheckRequest(BaseModel):
    model_type: ForecastModelType
    baseline_distribution: list[float] = Field(min_length=1)
    current_distribution: list[float] = Field(min_length=1)

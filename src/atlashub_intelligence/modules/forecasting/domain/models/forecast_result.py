from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .forecast_types import ForecastModelType, RiskSignalLevel, TrendDirection


class DemandForecastResult(BaseModel):
    snapshot_id: str
    org_id: str
    model_type: ForecastModelType = "DEMAND_FORECAST"
    model_version: str
    used_fallback: bool = False
    horizon_days: int = Field(ge=1, le=90)
    point_prediction: float
    lower_bound: float
    upper_bound: float
    confidence: float = Field(ge=0.0, le=1.0)
    data_as_of: datetime
    insufficient_data: bool = False
    limitations: list[str] = Field(default_factory=list)


class TrendDetectionResult(BaseModel):
    snapshot_id: str
    org_id: str
    model_type: ForecastModelType = "TREND_DETECTION"
    model_version: str
    used_fallback: bool = False
    direction: TrendDirection
    percentage_change: float
    material: bool
    confidence: float = Field(ge=0.0, le=1.0)
    data_as_of: datetime
    explanation: str
    limitations: list[str] = Field(default_factory=list)


class AnomalyDetectionResult(BaseModel):
    snapshot_id: str
    org_id: str
    model_type: ForecastModelType = "ANOMALY_DETECTION"
    model_version: str
    used_fallback: bool = False
    anomaly_score: float = Field(ge=0.0, le=1.0)
    is_anomalous: bool
    risk_signal: RiskSignalLevel
    reasons: list[str] = Field(default_factory=list)
    requires_human_review: bool = True
    data_as_of: datetime
    limitations: list[str] = Field(default_factory=list)


class FinancingRiskResult(BaseModel):
    snapshot_id: str
    org_id: str
    model_type: ForecastModelType = "RISK_PREDICTION"
    model_version: str
    used_fallback: bool = False
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_band: RiskSignalLevel
    confidence: float = Field(ge=0.0, le=1.0)
    factors: list[str] = Field(default_factory=list)
    outcome_dataset_validated: bool = False
    data_as_of: datetime
    limitations: list[str] = Field(default_factory=list)


class DriftEvaluationReport(BaseModel):
    model_type: ForecastModelType
    version: str
    psi_score: float = Field(ge=0.0)
    drift_detected: bool
    recommended_action: Literal[
        "KEEP_ACTIVE",
        "FALLBACK_TO_DETERMINISTIC",
        "RETRAIN_REQUIRED",
    ]
    evaluated_at: datetime

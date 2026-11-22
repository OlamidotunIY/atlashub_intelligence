from pydantic import BaseModel, Field

from .business_feature_snapshot import (
    DEFAULT_FEATURE_SCHEMA_HASH,
    DEFAULT_FEATURE_SCHEMA_VERSION,
)
from .forecast_types import ForecastModelType


class ModelRelease(BaseModel):
    model_type: ForecastModelType
    version: str = "1.0.0-det"
    feature_schema_version: str = DEFAULT_FEATURE_SCHEMA_VERSION
    feature_schema_hash: str = DEFAULT_FEATURE_SCHEMA_HASH
    approved: bool = True
    drift_detected: bool = False
    fallback_only: bool = False
    validation_accuracy: float = Field(default=0.85, ge=0.0, le=1.0)

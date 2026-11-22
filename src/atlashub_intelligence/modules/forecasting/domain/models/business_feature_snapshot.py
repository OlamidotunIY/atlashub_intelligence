from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from .forecast_types import DataQualityStatus

DEFAULT_FEATURE_SCHEMA_VERSION = "v1"
DEFAULT_FEATURE_SCHEMA_HASH = "sha256:atlas-features-v1"


class BusinessFeatureSnapshot(BaseModel):
    snapshot_id: str = Field(min_length=1)
    org_id: str = Field(min_length=1)
    environment: Literal["TEST", "LIVE"] = "LIVE"
    schema_version: str = DEFAULT_FEATURE_SCHEMA_VERSION
    schema_hash: str = DEFAULT_FEATURE_SCHEMA_HASH
    window_start: datetime
    window_end: datetime
    as_of: datetime
    completeness: DataQualityStatus = "COMPLETE"
    metric_values: dict[str, Any] = Field(default_factory=dict)
    daily_series: list[float] = Field(default_factory=list)
    source_projection_hashes: dict[str, str] = Field(default_factory=dict)

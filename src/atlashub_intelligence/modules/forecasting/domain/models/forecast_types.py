from typing import Literal

ForecastModelType = Literal[
    "DEMAND_FORECAST",
    "TREND_DETECTION",
    "ANOMALY_DETECTION",
    "RISK_PREDICTION",
]

DataQualityStatus = Literal[
    "COMPLETE",
    "PARTIAL",
    "INSUFFICIENT_DATA",
    "STALE",
]

RiskSignalLevel = Literal[
    "NORMAL",
    "ELEVATED",
    "HIGH_RISK",
    "INSUFFICIENT_DATA",
]

TrendDirection = Literal[
    "UP",
    "DOWN",
    "FLAT",
    "INSUFFICIENT_DATA",
]

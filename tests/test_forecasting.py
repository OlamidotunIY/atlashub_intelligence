import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from atlashub_intelligence.main import create_app
from atlashub_intelligence.modules.forecasting.application.use_cases import (
    DetectBehaviourAnomalyUseCase,
    DetectBusinessTrendUseCase,
    EvaluateModelDriftUseCase,
    PredictFinancingRiskUseCase,
    RunDemandForecastUseCase,
)
from atlashub_intelligence.modules.forecasting.domain.models import (
    DEFAULT_FEATURE_SCHEMA_HASH,
    DEFAULT_FEATURE_SCHEMA_VERSION,
    BusinessFeatureSnapshot,
    DataQualityStatus,
)
from atlashub_intelligence.modules.forecasting.infrastructure.engines import (
    StatisticalForecastingEngine,
)
from atlashub_intelligence.modules.forecasting.infrastructure.registry import (
    InMemoryForecastModelRegistry,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import (
    PrincipalContextVerifier,
    ServiceAuthManager,
)


def _claims(*, org_id: str | None = "org-fc-1") -> PrincipalContextClaims:
    return PrincipalContextClaims(
        user_id="user-fc-1",
        org_id=org_id,
        conversation_id="conv-fc-1",
        payment_environment="LIVE",
        permissions_snapshot=["analytics:read", "intelligence:read"],
        billing_tier="PRO",
        iat=1700000000,
        exp=1900000000,
    )


def _snapshot(
    *,
    org_id: str = "org-fc-1",
    completeness: DataQualityStatus = "COMPLETE",
    schema_hash: str = DEFAULT_FEATURE_SCHEMA_HASH,
    daily_series: list[float] | None = None,
    metric_values: dict[str, Any] | None = None,
) -> BusinessFeatureSnapshot:
    now = datetime(2026, 11, 22, 2, 0, tzinfo=UTC)
    return BusinessFeatureSnapshot(
        snapshot_id="snap-100",
        org_id=org_id,
        environment="LIVE",
        schema_version=DEFAULT_FEATURE_SCHEMA_VERSION,
        schema_hash=schema_hash,
        window_start=now - timedelta(days=30),
        window_end=now,
        as_of=now,
        completeness=completeness,
        daily_series=(
            daily_series if daily_series is not None else [12.0, 14.0, 13.0, 16.0, 18.0, 20.0]
        ),
        metric_values=metric_values or {},
    )


async def test_cross_tenant_snapshot_rejected_and_schema_mismatch_triggers_fallback() -> None:
    registry = InMemoryForecastModelRegistry()
    engine = StatisticalForecastingEngine()
    forecast = RunDemandForecastUseCase(registry=registry, engine=engine)

    # Cross-org access denied
    with pytest.raises(AuthorizationError):
        await forecast.execute(
            snapshot=_snapshot(org_id="org-other"),
            principal_context=_claims(org_id="org-fc-1"),
            horizon_days=7,
        )

    # Schema hash mismatch forces deterministic fallback with lower confidence
    mismatch = await forecast.execute(
        snapshot=_snapshot(schema_hash="sha256:stale-schema"),
        principal_context=_claims(),
        horizon_days=7,
    )
    assert mismatch.used_fallback is True
    assert mismatch.model_version == "fallback-moving-avg-1.0.0"
    assert mismatch.confidence < 0.6
    assert any("schema_hash" in msg for msg in mismatch.limitations)

    # Insufficient data returns insufficient_data=True without hallucinated numbers
    insufficient = await forecast.execute(
        snapshot=_snapshot(completeness="INSUFFICIENT_DATA", daily_series=[]),
        principal_context=_claims(),
        horizon_days=7,
    )
    assert insufficient.insufficient_data is True
    assert insufficient.point_prediction == 0.0


async def test_trend_anomaly_non_fraud_financing_gate_and_drift_fallback() -> None:
    registry = InMemoryForecastModelRegistry()
    engine = StatisticalForecastingEngine()

    trend_uc = DetectBusinessTrendUseCase(registry=registry, engine=engine)
    anomaly_uc = DetectBehaviourAnomalyUseCase(registry=registry, engine=engine)
    risk_uc = PredictFinancingRiskUseCase(registry=registry, engine=engine)
    drift_uc = EvaluateModelDriftUseCase(registry=registry)
    demand_uc = RunDemandForecastUseCase(registry=registry, engine=engine)

    trend = await trend_uc.execute(
        snapshot=_snapshot(
            metric_values={"previousRevenue": 100000.0, "currentRevenue": 124500.0}
        ),
        principal_context=_claims(),
    )
    assert trend.direction == "UP"
    assert trend.percentage_change == 24.5
    assert trend.material is True

    anomaly = await anomaly_uc.execute(
        snapshot=_snapshot(
            metric_values={
                "currentWithdrawalAmount": 950000.0,
                "baselineWithdrawalMean": 150000.0,
                "baselineWithdrawalStd": 40000.0,
                "beneficiaryCount24h": 7,
                "chargebackRate": 0.04,
            }
        ),
        principal_context=_claims(),
    )
    assert anomaly.is_anomalous is True
    assert anomaly.risk_signal == "HIGH_RISK"
    assert anomaly.requires_human_review is True
    assert any("never independently asserts fraud" in note for note in anomaly.limitations)

    # Financing risk falls back cleanly when outcome_dataset_validated=False
    gated_risk = await risk_uc.execute(
        snapshot=_snapshot(
            metric_values={"overdueInstallments": 1, "debtServiceCoverageRatio": 1.05}
        ),
        principal_context=_claims(),
        outcome_dataset_validated=False,
    )
    assert gated_risk.used_fallback is True
    assert gated_risk.risk_band == "HIGH_RISK"
    assert gated_risk.outcome_dataset_validated is False

    # Model drift triggers deterministic fallback on subsequent demand forecasts
    drift_report = await drift_uc.execute(
        model_type="DEMAND_FORECAST",
        baseline_distribution=[0.5, 0.3, 0.2],
        current_distribution=[0.05, 0.15, 0.80],
    )
    assert drift_report.drift_detected is True
    assert drift_report.recommended_action == "FALLBACK_TO_DETERMINISTIC"

    post_drift = await demand_uc.execute(
        snapshot=_snapshot(),
        principal_context=_claims(),
        horizon_days=14,
    )
    assert post_drift.used_fallback is True


async def test_http_forecasting_endpoints(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)

    async with app.router.lifespan_context(app):
        peer_settings = test_settings.model_copy(
            update={
                "ai_service_issuer": test_settings.ai_expected_peer_issuer,
                "ai_backend_audience": test_settings.ai_service_audience,
            }
        )
        signer = ServiceAuthManager(peer_settings)
        principal_token = PrincipalContextVerifier(test_settings).mint(
            user_id="user-fc-http",
            org_id="org-fc-http",
            conversation_id="conv-fc-http",
            permissions_snapshot=["analytics:read"],
        )

        snap_dict = _snapshot(
            org_id="org-fc-http",
            metric_values={
                "previousRevenue": 200000.0,
                "currentRevenue": 170000.0,
                "overdueInstallments": 0,
                "debtServiceCoverageRatio": 1.8,
            },
        ).model_dump(mode="json")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            for path, payload in (
                ("/v1/forecasting/demand", {"snapshot": snap_dict, "horizon_days": 10}),
                ("/v1/forecasting/trend", {"snapshot": snap_dict}),
                ("/v1/forecasting/anomalies", {"snapshot": snap_dict}),
                (
                    "/v1/forecasting/financing-risk",
                    {"snapshot": snap_dict, "outcome_dataset_validated": True},
                ),
            ):
                body = json.dumps(payload).encode("utf-8")
                headers = signer.sign_outbound_headers(method="POST", path=path, body=body)
                headers["X-AtlasHub-Principal-Context"] = principal_token
                headers["Content-Type"] = "application/json"
                resp = await client.post(path, content=body, headers=headers)
                assert resp.status_code == 200

            drift_body = json.dumps(
                {
                    "model_type": "TREND_DETECTION",
                    "baseline_distribution": [0.4, 0.4, 0.2],
                    "current_distribution": [0.4, 0.4, 0.2],
                }
            ).encode("utf-8")
            d_headers = signer.sign_outbound_headers(
                method="POST", path="/v1/forecasting/drift-check", body=drift_body
            )
            d_headers["Content-Type"] = "application/json"
            d_resp = await client.post(
                "/v1/forecasting/drift-check", content=drift_body, headers=d_headers
            )
            assert d_resp.status_code == 200
            assert d_resp.json()["drift_detected"] is False

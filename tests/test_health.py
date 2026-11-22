from fastapi.testclient import TestClient

from atlashub_intelligence.main import create_app
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import ServiceAuthManager


def test_health_endpoint_returns_ok_and_correlation_header(test_settings: Settings) -> None:
    app = create_app(test_settings, connect_infra=False)
    with TestClient(app) as client:
        response = client.get("/v1/health", headers={"X-Correlation-Id": "req-health-1"})

    assert response.status_code == 200
    assert response.headers["X-Correlation-Id"] == "req-health-1"
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "atlashub-intelligence"
    assert body["environment"] == "test"
    assert body["configured_llm_providers"] == ["mock"]
    assert body["dependencies"]["llm"]["status"] == "ok"


def test_metrics_endpoint_requires_service_auth(test_settings: Settings) -> None:
    app = create_app(test_settings, connect_infra=False)
    with TestClient(app) as client:
        unauth = client.get("/v1/metrics")
        assert unauth.status_code == 401

        peer_settings = test_settings.model_copy(
            update={
                "ai_service_issuer": test_settings.ai_expected_peer_issuer,
                "ai_backend_audience": test_settings.ai_service_audience,
            }
        )
        headers = ServiceAuthManager(peer_settings).sign_outbound_headers(
            method="GET",
            path="/v1/metrics",
        )
        auth = client.get("/v1/metrics", headers=headers)
        assert auth.status_code == 200
        assert auth.json()["total_turns"] == 0

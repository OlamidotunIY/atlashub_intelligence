import pytest
from pydantic import SecretStr

from atlashub_intelligence.shared.infrastructure.config import Settings


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        allow_mock_llm=True,
        ai_service_auth_secret=SecretStr("test-service-auth-secret-32chars-xx"),
        ai_service_hmac_secret=SecretStr("test-service-hmac-secret-32chars-xx"),
        ai_principal_context_secret=SecretStr("test-principal-context-secret-32ch"),
    )

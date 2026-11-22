import pytest
from pydantic import SecretStr, ValidationError

from atlashub_intelligence.shared.infrastructure.config import Settings


def test_development_settings_defaults() -> None:
    cfg = Settings(app_env="development")
    assert cfg.app_name == "atlashub-intelligence"
    assert cfg.app_port == 8001
    assert cfg.is_production_like is False


def test_production_requires_non_default_secrets_and_real_api_key() -> None:
    with pytest.raises(ValidationError, match="non-default secret"):
        Settings(
            app_env="production",
            allow_mock_llm=False,
            gemini_api_key=SecretStr("real-gemini-key"),
        )


def test_production_forbids_mock_llm() -> None:
    with pytest.raises(ValidationError, match="ALLOW_MOCK_LLM"):
        Settings(
            app_env="staging",
            allow_mock_llm=True,
            ai_service_auth_secret=SecretStr("prod-service-auth-secret-32chars-xx"),
            ai_service_hmac_secret=SecretStr("prod-service-hmac-secret-32chars-xx"),
            ai_principal_context_secret=SecretStr("prod-principal-context-secret-32ch"),
            gemini_api_key=SecretStr("real-gemini-key"),
        )


def test_production_requires_at_least_one_llm_key() -> None:
    with pytest.raises(ValidationError, match="At least one real LLM API key"):
        Settings(
            app_env="production",
            allow_mock_llm=False,
            ai_service_auth_secret=SecretStr("prod-service-auth-secret-32chars-xx"),
            ai_service_hmac_secret=SecretStr("prod-service-hmac-secret-32chars-xx"),
            ai_principal_context_secret=SecretStr("prod-principal-context-secret-32ch"),
        )


def test_production_succeeds_with_valid_secrets_and_provider_key() -> None:
    cfg = Settings(
        app_env="production",
        allow_mock_llm=False,
        ai_service_auth_secret=SecretStr("prod-service-auth-secret-32chars-xx"),
        ai_service_hmac_secret=SecretStr("prod-service-hmac-secret-32chars-xx"),
        ai_principal_context_secret=SecretStr("prod-principal-context-secret-32ch"),
        groq_api_key=SecretStr("gsk_real_key_example"),
    )
    assert cfg.is_production_like is True

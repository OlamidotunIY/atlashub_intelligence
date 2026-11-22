from atlashub_intelligence.modules.agent.domain.policies import ArgumentSanitizer


def test_argument_sanitizer_removes_sensitive_identity_keys_recursively() -> None:
    sanitizer = ArgumentSanitizer()
    raw = {
        "orgId": "999",
        "organization_id": "888",
        "user_id": "user-evil",
        "permissions": ["ADMIN"],
        "dateRangeDays": 30,
        "filters": {
            "outletId": "out-1",
            "account_id": "acct-override",
            "nested": [{"paymentEnvironment": "LIVE", "sku": "SKU-1"}],
        },
    }

    cleaned = sanitizer.sanitize(raw)
    assert cleaned == {
        "dateRangeDays": 30,
        "filters": {
            "outletId": "out-1",
            "nested": [{"sku": "SKU-1"}],
        },
    }

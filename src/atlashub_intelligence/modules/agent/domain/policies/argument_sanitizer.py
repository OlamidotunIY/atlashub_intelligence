from typing import Any


class ArgumentSanitizer:
    """Strips protected identity, tenant, and authorization fields from LLM tool arguments."""

    _FORBIDDEN_KEYS: frozenset[str] = frozenset(
        {
            "org_id",
            "orgid",
            "organization_id",
            "organizationid",
            "user_id",
            "userid",
            "account_id",
            "accountid",
            "payment_environment",
            "paymentenvironment",
            "permissions",
            "permissions_snapshot",
            "billing_tier",
            "role",
            "roles",
            "approved_action_id",
            "approvedactionid",
        }
    )

    def sanitize(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._sanitize_dict(arguments)

    def _sanitize_dict(self, payload: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for key, value in payload.items():
            if key.lower() in self._FORBIDDEN_KEYS:
                continue
            cleaned[key] = self._sanitize_value(value)
        return cleaned

    def _sanitize_value(self, value: Any) -> Any:
        if isinstance(value, dict):
            return self._sanitize_dict(value)
        if isinstance(value, list):
            return [self._sanitize_value(item) for item in value]
        return value

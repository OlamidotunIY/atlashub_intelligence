from atlashub_intelligence.modules.agent.domain.policies import ToolArgumentValidator


def test_tool_argument_validator_checks_schema_constraints() -> None:
    validator = ToolArgumentValidator()
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["period"],
        "properties": {
            "period": {"type": "string", "enum": ["7d", "30d", "90d"]},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            "includeClosed": {"type": "boolean"},
        },
    }

    ok = validator.validate({"period": "30d", "limit": 10, "includeClosed": False}, schema)
    assert ok.valid
    assert ok.errors == []

    bad = validator.validate({"limit": 100, "extra": True}, schema)
    assert not bad.valid
    assert len(bad.errors) == 3

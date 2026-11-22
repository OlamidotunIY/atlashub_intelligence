from typing import Any

from pydantic import BaseModel, Field


class ArgumentValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class ToolArgumentValidator:
    """Validates sanitized LLM tool arguments against a JSON Schema subset."""

    def validate(
        self,
        arguments: dict[str, Any],
        schema: dict[str, Any],
    ) -> ArgumentValidationResult:
        if not schema:
            return ArgumentValidationResult(valid=True)

        errors: list[str] = []
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        additional_properties = schema.get("additionalProperties", True)

        if isinstance(required, list):
            for field in required:
                if field not in arguments or arguments[field] is None:
                    errors.append(f"Missing required argument '{field}'.")

        if additional_properties is False and isinstance(properties, dict):
            for key in arguments:
                if key not in properties:
                    errors.append(f"Unexpected argument '{key}'.")

        if isinstance(properties, dict):
            for field, prop_schema in properties.items():
                if field not in arguments or arguments[field] is None:
                    continue
                if isinstance(prop_schema, dict):
                    self._validate_value(
                        field=field,
                        value=arguments[field],
                        prop_schema=prop_schema,
                        errors=errors,
                    )

        return ArgumentValidationResult(valid=len(errors) == 0, errors=errors)

    def _validate_value(
        self,
        *,
        field: str,
        value: Any,
        prop_schema: dict[str, Any],
        errors: list[str],
    ) -> None:
        expected_type = prop_schema.get("type")
        if expected_type == "string":
            if not isinstance(value, str):
                errors.append(f"Argument '{field}' must be a string.")
                return
            min_len = prop_schema.get("minLength")
            max_len = prop_schema.get("maxLength")
            if isinstance(min_len, int) and len(value) < min_len:
                errors.append(f"Argument '{field}' length must be >= {min_len}.")
            if isinstance(max_len, int) and len(value) > max_len:
                errors.append(f"Argument '{field}' length must be <= {max_len}.")
        elif expected_type == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                errors.append(f"Argument '{field}' must be an integer.")
                return
            self._validate_bounds(field=field, value=value, prop_schema=prop_schema, errors=errors)
        elif expected_type == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"Argument '{field}' must be a number.")
                return
            self._validate_bounds(field=field, value=value, prop_schema=prop_schema, errors=errors)
        elif expected_type == "boolean":
            if not isinstance(value, bool):
                errors.append(f"Argument '{field}' must be a boolean.")
                return
        elif expected_type == "array":
            if not isinstance(value, list):
                errors.append(f"Argument '{field}' must be an array.")
                return
        elif expected_type == "object" and not isinstance(value, dict):
            errors.append(f"Argument '{field}' must be an object.")
            return

        enum_values = prop_schema.get("enum")
        if isinstance(enum_values, list) and value not in enum_values:
            errors.append(f"Argument '{field}' must be one of {enum_values}.")

    @staticmethod
    def _validate_bounds(
        *,
        field: str,
        value: int | float,
        prop_schema: dict[str, Any],
        errors: list[str],
    ) -> None:
        minimum = prop_schema.get("minimum")
        maximum = prop_schema.get("maximum")
        if isinstance(minimum, (int, float)) and value < minimum:
            errors.append(f"Argument '{field}' must be >= {minimum}.")
        if isinstance(maximum, (int, float)) and value > maximum:
            errors.append(f"Argument '{field}' must be <= {maximum}.")

from pydantic import BaseModel, Field

from atlashub_intelligence.modules.forecasting.domain.models import (
    BusinessFeatureSnapshot,
    ModelRelease,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class FeatureValidationDecision(BaseModel):
    eligible_for_ml: bool
    force_fallback: bool
    insufficient_data: bool
    reasons: list[str] = Field(default_factory=list)


class FeatureSchemaValidator:
    """Validates tenant ownership, schema fingerprint match, and data completeness."""

    def validate(
        self,
        *,
        snapshot: BusinessFeatureSnapshot,
        principal_context: PrincipalContextClaims,
        release: ModelRelease | None,
    ) -> FeatureValidationDecision:
        if not principal_context.org_id or snapshot.org_id != principal_context.org_id:
            raise AuthorizationError(
                "Cross-organization feature snapshot access is strictly prohibited."
            )

        reasons: list[str] = []
        insufficient = snapshot.completeness == "INSUFFICIENT_DATA"
        if insufficient:
            reasons.append("Feature snapshot reports INSUFFICIENT_DATA.")

        if snapshot.completeness in {"PARTIAL", "STALE"}:
            reasons.append(f"Feature snapshot data quality is {snapshot.completeness}.")

        schema_mismatch = False
        if release is None:
            reasons.append("No active model release found; using deterministic fallback.")
        else:
            if snapshot.schema_version != release.feature_schema_version:
                schema_mismatch = True
                reasons.append(
                    f"Feature schema_version mismatch: got '{snapshot.schema_version}', "
                    f"expected '{release.feature_schema_version}'."
                )
            if snapshot.schema_hash != release.feature_schema_hash:
                schema_mismatch = True
                reasons.append(
                    f"Feature schema_hash mismatch: got '{snapshot.schema_hash}', "
                    f"expected '{release.feature_schema_hash}'."
                )
            if not release.approved:
                reasons.append("Model release is not approved for online inference.")
            if release.drift_detected or release.fallback_only:
                reasons.append("Model release flagged for deterministic fallback due to drift.")

        force_fallback = (
            release is None
            or not release.approved
            or release.drift_detected
            or release.fallback_only
            or schema_mismatch
            or snapshot.completeness in {"PARTIAL", "STALE"}
        )

        return FeatureValidationDecision(
            eligible_for_ml=not insufficient and not force_fallback,
            force_fallback=force_fallback,
            insufficient_data=insufficient,
            reasons=reasons,
        )

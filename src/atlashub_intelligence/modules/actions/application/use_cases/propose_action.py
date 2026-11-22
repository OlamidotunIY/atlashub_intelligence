import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from atlashub_intelligence.modules.actions.domain.models import ActionProposal
from atlashub_intelligence.modules.actions.domain.policies import (
    ActionRiskPolicy,
    DryRunPreviewBuilder,
)
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.modules.agent.domain.policies import (
    ArgumentSanitizer,
    ToolArgumentValidator,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ProposeActionUseCase:
    """Validates, sanitizes, previews, and stores an idempotent ActionProposal."""

    def __init__(
        self,
        *,
        store: ActionProposalStorePort,
        risk_policy: ActionRiskPolicy | None = None,
        preview_builder: DryRunPreviewBuilder | None = None,
        sanitizer: ArgumentSanitizer | None = None,
        validator: ToolArgumentValidator | None = None,
        default_ttl_seconds: int = 900,
    ) -> None:
        self._store = store
        self._risk_policy = risk_policy or ActionRiskPolicy()
        self._preview_builder = preview_builder or DryRunPreviewBuilder()
        self._sanitizer = sanitizer or ArgumentSanitizer()
        self._validator = validator or ToolArgumentValidator()
        self._default_ttl_seconds = default_ttl_seconds

    async def execute(
        self,
        *,
        principal_context: PrincipalContextClaims,
        conversation_id: str,
        tool_id: str,
        tool_version: str = "1.0.0",
        arguments: dict[str, Any],
        parameters_schema: dict[str, Any] | None = None,
        declared_risk: str | None = None,
        required_permission: str | None = None,
        human_summary: str | None = None,
        idempotency_key: str | None = None,
    ) -> ActionProposal:
        if not principal_context.org_id or not principal_context.org_id.strip():
            raise AuthorizationError(
                "An active organization ID is required to propose state-changing actions."
            )

        org_id = principal_context.org_id.strip()
        perms = set(principal_context.permissions_snapshot)
        if required_permission and perms and required_permission not in perms:
            raise AuthorizationError(
                f"Missing required permission '{required_permission}' to propose '{tool_id}'."
            )

        sanitized_args = self._sanitizer.sanitize(arguments)
        if parameters_schema:
            validation = self._validator.validate(sanitized_args, parameters_schema)
            if not validation.valid:
                raise ValueError("; ".join(validation.errors))

        args_hash = self._risk_policy.hash_arguments(sanitized_args)
        effective_key = idempotency_key or self._risk_policy.derive_idempotency_key(
            org_id=org_id,
            conversation_id=conversation_id,
            tool_id=tool_id,
            arguments_hash=args_hash,
        )

        existing = await self._store.find_by_idempotency_key(
            org_id=org_id,
            idempotency_key=effective_key,
        )
        if existing is not None and existing.status not in {"FAILED", "REJECTED", "EXPIRED"}:
            return existing

        risk_tier, requires_maker_checker = self._risk_policy.classify_risk(
            tool_id=tool_id,
            declared_risk=declared_risk,
        )
        preview = self._preview_builder.build_preview(
            tool_id=tool_id,
            org_id=org_id,
            risk_tier=risk_tier,
            requires_maker_checker=requires_maker_checker,
            arguments=sanitized_args,
            human_summary=human_summary,
        )

        now = datetime.now(UTC)
        proposal = ActionProposal(
            proposal_id=f"prop-{uuid.uuid4().hex[:14]}",
            conversation_id=conversation_id,
            org_id=org_id,
            created_by_user_id=principal_context.user_id,
            tool_id=tool_id,
            tool_version=tool_version,
            risk_tier=risk_tier,
            arguments=sanitized_args,
            arguments_hash=args_hash,
            idempotency_key=effective_key,
            human_summary=preview.summary,
            preview=preview,
            status="AWAITING_APPROVAL",
            requires_maker_checker=requires_maker_checker,
            required_permission=required_permission,
            created_at=now,
            expires_at=now + timedelta(seconds=self._default_ttl_seconds),
            updated_at=now,
        )
        return await self._store.save(proposal)

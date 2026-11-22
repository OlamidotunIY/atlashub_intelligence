from datetime import UTC, datetime

from atlashub_intelligence.modules.actions.domain.models import ActionProposal
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims


class ApprovalGatePolicy:
    """Enforces tenant ownership, expiry, maker-checker, and dual-gate approval rules."""

    def validate_approval(
        self,
        *,
        proposal: ActionProposal,
        approver: PrincipalContextClaims,
        now: datetime | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        self._assert_org_owner(proposal=proposal, principal=approver)
        self._assert_not_expired(proposal=proposal, now=current)

        if proposal.status not in {"PROPOSED", "AWAITING_APPROVAL"}:
            raise AuthorizationError(
                f"Proposal '{proposal.proposal_id}' cannot be approved in status "
                f"'{proposal.status}'."
            )

        if proposal.requires_maker_checker and approver.user_id == proposal.created_by_user_id:
            raise AuthorizationError(
                "Maker-checker policy forbids self-approval for sensitive financial actions."
            )

        perms = set(approver.permissions_snapshot)
        if proposal.required_permission and perms and proposal.required_permission not in perms:
            raise AuthorizationError(
                f"Missing required permission '{proposal.required_permission}' to approve action."
            )

    def validate_rejection(
        self,
        *,
        proposal: ActionProposal,
        actor: PrincipalContextClaims,
    ) -> None:
        self._assert_org_owner(proposal=proposal, principal=actor)
        if proposal.status not in {"PROPOSED", "AWAITING_APPROVAL"}:
            raise AuthorizationError(
                f"Proposal '{proposal.proposal_id}' cannot be rejected in status "
                f"'{proposal.status}'."
            )

    def validate_ready_for_execution(
        self,
        *,
        proposal: ActionProposal,
        executor: PrincipalContextClaims,
        now: datetime | None = None,
    ) -> None:
        current = now or datetime.now(UTC)
        self._assert_org_owner(proposal=proposal, principal=executor)

        if proposal.status == "COMPLETED":
            return

        self._assert_not_expired(proposal=proposal, now=current)
        if proposal.status != "APPROVED":
            raise AuthorizationError(
                f"Proposal '{proposal.proposal_id}' is '{proposal.status}'; explicit approval "
                "is required before execution."
            )

        if not proposal.approved_action_id or not proposal.approved_action_id.strip():
            raise AuthorizationError(
                f"Proposal '{proposal.proposal_id}' lacks a signed approved_action_id."
            )

    @staticmethod
    def _assert_org_owner(
        *,
        proposal: ActionProposal,
        principal: PrincipalContextClaims,
    ) -> None:
        if not principal.org_id or principal.org_id != proposal.org_id:
            raise AuthorizationError(
                "Cross-organization access to action proposals is strictly prohibited."
            )

    @staticmethod
    def _assert_not_expired(*, proposal: ActionProposal, now: datetime) -> None:
        expires = proposal.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        if now > expires:
            raise AuthorizationError(
                f"Action proposal '{proposal.proposal_id}' has expired."
            )

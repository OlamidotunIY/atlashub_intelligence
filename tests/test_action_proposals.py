import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from atlashub_intelligence.main import create_app
from atlashub_intelligence.modules.actions.application.use_cases import (
    ApproveActionProposalUseCase,
    ExecuteApprovedActionUseCase,
    ListActionProposalsUseCase,
    ProposeActionUseCase,
    RejectActionProposalUseCase,
)
from atlashub_intelligence.modules.actions.infrastructure.persistence import (
    InMemoryActionProposalStore,
)
from atlashub_intelligence.shared.domain.errors import AuthorizationError
from atlashub_intelligence.shared.domain.models import PrincipalContextClaims
from atlashub_intelligence.shared.domain.ports import AtlasBackendPort
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.security import (
    PrincipalContextVerifier,
    ServiceAuthManager,
)


class FakeActionBackend(AtlasBackendPort):
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def ping_health(self) -> bool:
        return True

    async def list_authorized_tools(
        self,
        *,
        principal_context_token: str,
        conversation_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {"tools": []}

    async def execute_authorized_tool(
        self,
        *,
        principal_context_token: str,
        tool_id: str,
        tool_version: str,
        arguments: dict[str, Any],
        idempotency_key: str,
        correlation_id: str,
        approved_action_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "tool_id": tool_id,
                "arguments": arguments,
                "idempotency_key": idempotency_key,
                "approved_action_id": approved_action_id,
            }
        )
        return {
            "executionId": f"exec-{len(self.calls)}",
            "status": "COMPLETED",
            "result": {"applied": True, "toolId": tool_id},
        }

    async def check_ai_quota(
        self,
        *,
        principal_context_token: str,
        requested_credits: int,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {"allowed": True}

    async def consume_ai_credits(
        self,
        *,
        principal_context_token: str,
        credits: int,
        reason: str,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        return {"success": True}


def _claims(
    *,
    user_id: str = "user-maker",
    org_id: str | None = "org-act-1",
    perms: list[str] | None = None,
) -> PrincipalContextClaims:
    return PrincipalContextClaims(
        user_id=user_id,
        org_id=org_id,
        conversation_id="conv-act-1",
        payment_environment="LIVE",
        permissions_snapshot=perms or ["inventory:write", "finance:payout"],
        billing_tier="PRO",
        iat=1700000000,
        exp=1900000000,
    )


async def test_propose_idempotency_preview_and_unapproved_block() -> None:
    store = InMemoryActionProposalStore()
    backend = FakeActionBackend()
    propose = ProposeActionUseCase(store=store)
    execute = ExecuteApprovedActionUseCase(store=store, backend_client=backend)

    maker = _claims(user_id="maker-1", org_id="org-1")
    first = await propose.execute(
        principal_context=maker,
        conversation_id="conv-1",
        tool_id="adjust_stock",
        arguments={"sku": "RICE-50KG", "delta": 15, "orgId": "other-org"},
    )
    second = await propose.execute(
        principal_context=maker,
        conversation_id="conv-1",
        tool_id="adjust_stock",
        arguments={"sku": "RICE-50KG", "delta": 15},
    )
    assert first.proposal_id == second.proposal_id
    assert first.arguments == {"sku": "RICE-50KG", "delta": 15}
    assert first.risk_tier == "HIGH_RISK"
    assert first.status == "AWAITING_APPROVAL"
    assert first.preview.requires_step_up_auth

    with pytest.raises(AuthorizationError):
        await execute.execute(
            proposal_id=first.proposal_id,
            executor=maker,
            raw_principal_context_token="tok",
            correlation_id="corr-1",
        )
    assert backend.calls == []

    # Zero-org cannot propose actions
    with pytest.raises(AuthorizationError):
        await propose.execute(
            principal_context=_claims(org_id=None),
            conversation_id="conv-0",
            tool_id="adjust_stock",
            arguments={"sku": "X"},
        )


async def test_maker_checker_cross_org_expiry_and_idempotent_replay() -> None:
    store = InMemoryActionProposalStore()
    backend = FakeActionBackend()
    propose = ProposeActionUseCase(store=store)
    execute = ExecuteApprovedActionUseCase(store=store, backend_client=backend)
    approve = ApproveActionProposalUseCase(store=store, execute_use_case=execute)

    maker = _claims(user_id="maker-1", org_id="org-1")
    checker = _claims(user_id="checker-2", org_id="org-1")
    foreign = _claims(user_id="checker-9", org_id="org-foreign")

    payout = await propose.execute(
        principal_context=maker,
        conversation_id="conv-fin",
        tool_id="payout_vendor",
        arguments={"vendorId": "ven-9", "amountNgn": 250000},
    )
    assert payout.requires_maker_checker is True

    # Self-approval blocked
    with pytest.raises(AuthorizationError):
        await approve.execute(
            proposal_id=payout.proposal_id,
            approver=maker,
            raw_principal_context_token="tok-maker",
            correlation_id="corr-self",
        )

    # Cross-org approval blocked
    with pytest.raises(AuthorizationError):
        await approve.execute(
            proposal_id=payout.proposal_id,
            approver=foreign,
            raw_principal_context_token="tok-foreign",
            correlation_id="corr-foreign",
        )

    # Second authorized user inside org-1 succeeds and passes approved_action_id to backend
    updated, outcome = await approve.execute(
        proposal_id=payout.proposal_id,
        approver=checker,
        raw_principal_context_token="tok-checker",
        correlation_id="corr-ok",
        execute_immediately=True,
    )
    assert updated.status == "COMPLETED"
    assert outcome is not None
    assert outcome.approved_action_id is not None
    assert len(backend.calls) == 1
    assert backend.calls[0]["approved_action_id"] == outcome.approved_action_id

    # Re-executing completed action returns cached replay with zero duplicate backend calls
    replayed = await execute.execute(
        proposal_id=payout.proposal_id,
        executor=checker,
        raw_principal_context_token="tok-checker",
        correlation_id="corr-replay",
    )
    assert replayed.replayed is True
    assert len(backend.calls) == 1

    # Expired proposal cannot be approved
    expired = await propose.execute(
        principal_context=maker,
        conversation_id="conv-exp",
        tool_id="create_product",
        arguments={"name": "Sugar"},
    )
    await store.save(
        expired.model_copy(update={"expires_at": datetime.now(UTC) - timedelta(seconds=5)})
    )
    with pytest.raises(AuthorizationError):
        await approve.execute(
            proposal_id=expired.proposal_id,
            approver=checker,
            raw_principal_context_token="tok-checker",
            correlation_id="corr-exp",
        )


async def test_http_actions_endpoints_and_reject_flow(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, connect_infra=False)

    async with app.router.lifespan_context(app):
        container = app.state.container
        fake_backend = FakeActionBackend()
        container.execute_approved_action = ExecuteApprovedActionUseCase(
            store=container.action_store,
            backend_client=fake_backend,
        )
        container.approve_action_proposal = ApproveActionProposalUseCase(
            store=container.action_store,
            execute_use_case=container.execute_approved_action,
        )
        container.reject_action_proposal = RejectActionProposalUseCase(store=container.action_store)
        container.list_action_proposals = ListActionProposalsUseCase(store=container.action_store)

        peer_settings = test_settings.model_copy(
            update={
                "ai_service_issuer": test_settings.ai_expected_peer_issuer,
                "ai_backend_audience": test_settings.ai_service_audience,
            }
        )
        signer = ServiceAuthManager(peer_settings)
        verifier = PrincipalContextVerifier(test_settings)
        principal_token = verifier.mint(
            user_id="user-ops-1",
            org_id="org-ops-7",
            conversation_id="conv-ops-1",
            permissions_snapshot=["inventory:write"],
        )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            propose_body = json.dumps(
                {
                    "tool_id": "adjust_stock",
                    "arguments": {"sku": "FLOUR-10KG", "delta": 8},
                    "human_summary": "Increase FLOUR-10KG stock by 8 after count.",
                }
            ).encode("utf-8")
            p_headers = signer.sign_outbound_headers(
                method="POST", path="/v1/actions/proposals", body=propose_body
            )
            p_headers["X-AtlasHub-Principal-Context"] = principal_token
            p_headers["Content-Type"] = "application/json"

            p_resp = await client.post(
                "/v1/actions/proposals", content=propose_body, headers=p_headers
            )
            assert p_resp.status_code == 200
            prop_id = p_resp.json()["proposal_id"]

            list_headers = signer.sign_outbound_headers(method="GET", path="/v1/actions/proposals")
            list_headers["X-AtlasHub-Principal-Context"] = principal_token
            list_resp = await client.get("/v1/actions/proposals", headers=list_headers)
            assert list_resp.status_code == 200
            assert len(list_resp.json()) == 1

            app_body = json.dumps({"execute_immediately": True}).encode("utf-8")
            app_headers = signer.sign_outbound_headers(
                method="POST",
                path=f"/v1/actions/proposals/{prop_id}/approve",
                body=app_body,
            )
            app_headers["X-AtlasHub-Principal-Context"] = principal_token
            app_headers["Content-Type"] = "application/json"
            app_resp = await client.post(
                f"/v1/actions/proposals/{prop_id}/approve",
                content=app_body,
                headers=app_headers,
            )
            assert app_resp.status_code == 200
            assert app_resp.json()["status"] == "COMPLETED"
            assert app_resp.json()["outcome"]["approved_action_id"] is not None

            # Create a second proposal and reject it
            second_body = json.dumps(
                {"tool_id": "create_outlet", "arguments": {"name": "Abuja Annex"}}
            ).encode("utf-8")
            s_headers = signer.sign_outbound_headers(
                method="POST", path="/v1/actions/proposals", body=second_body
            )
            s_headers["X-AtlasHub-Principal-Context"] = principal_token
            s_headers["Content-Type"] = "application/json"
            s_resp = await client.post(
                "/v1/actions/proposals", content=second_body, headers=s_headers
            )
            second_id = s_resp.json()["proposal_id"]

            rej_body = json.dumps({"reason": "Wrong outlet region"}).encode("utf-8")
            r_headers = signer.sign_outbound_headers(
                method="POST",
                path=f"/v1/actions/proposals/{second_id}/reject",
                body=rej_body,
            )
            r_headers["X-AtlasHub-Principal-Context"] = principal_token
            r_headers["Content-Type"] = "application/json"
            r_resp = await client.post(
                f"/v1/actions/proposals/{second_id}/reject",
                content=rej_body,
                headers=r_headers,
            )
            assert r_resp.status_code == 200
            assert r_resp.json()["status"] == "REJECTED"
            assert r_resp.json()["rejected_reason"] == "Wrong outlet region"

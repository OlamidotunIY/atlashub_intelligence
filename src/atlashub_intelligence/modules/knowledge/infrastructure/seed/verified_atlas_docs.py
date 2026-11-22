from atlashub_intelligence.modules.knowledge.application.use_cases import (
    IngestKnowledgeDocumentUseCase,
)
from atlashub_intelligence.modules.knowledge.domain.models import KnowledgeDocumentInput

VERIFIED_ATLAS_DOCS: tuple[KnowledgeDocumentInput, ...] = (
    KnowledgeDocumentInput(
        document_id="atlas-guide-onboarding-org",
        scope="global",
        doc_type="help_article",
        title="Getting Started with AtlasHub Organizations & Outlets",
        source_uri="docs://atlashub/guides/onboarding-organizations",
        content=(
            "# AtlasHub Workspace & Organization Setup\n\n"
            "Every business record in AtlasHub—POS sales, outlets, stock ledgers, accounting "
            "entries, and financing facilities—belongs strictly to one organization.\n\n"
            "## Zero-Organization Sessions\n\n"
            "If you have signed up without creating or joining an organization yet, Atlas "
            "Intelligence can answer general AtlasHub onboarding questions, explain features, "
            "and guide workspace setup, while business health and financial read tools stay "
            "disabled until an active organization is selected."
        ),
    ),
    KnowledgeDocumentInput(
        document_id="atlas-guide-profit-margin-kpis",
        scope="global",
        doc_type="product_guide",
        title="How AtlasHub Computes Gross Profit, Net Margin, and COGS",
        source_uri="docs://atlashub/analytics/profit-and-margin",
        content=(
            "# Profit & Margin Definitions\n\n"
            "AtlasHub computes gross profit as recognized net revenue minus Cost of Goods Sold "
            "(COGS) pulled from weighted-average inventory valuation and finalized POS orders.\n\n"
            "## Investigating Margin Drops\n\n"
            "Margin drops typically stem from supplier cost increases, unrecorded shrinkage or "
            "wastage adjustments, promotional discounting at specific outlets, or elevated "
            "payment processing and delivery expenses."
        ),
    ),
    KnowledgeDocumentInput(
        document_id="atlas-playbook-restock-safety-stock",
        scope="global",
        doc_type="inventory_rule",
        title="Inventory Restock, Lead-Time, and Safety Stock Playbook",
        source_uri="docs://atlashub/inventory/restock-playbook",
        content=(
            "# Restock Recommendations & Reorder Points\n\n"
            "AtlasHub calculates suggested reorder points from rolling 30-day average daily "
            "sales velocity multiplied by supplier lead time plus a safety-stock buffer.\n\n"
            "## Purchase Order Safety Gate\n\n"
            "AI assistants may inspect low-stock alerts and draft restock proposals, but live "
            "purchase orders require explicit user review and confirmation before submission."
        ),
    ),
    KnowledgeDocumentInput(
        document_id="atlas-policy-financing-readiness",
        scope="global",
        doc_type="credit_policy",
        title="Working Capital Financing Readiness & Facility Health Criteria",
        source_uri="docs://atlashub/financing/readiness-and-facilities",
        content=(
            "# Financing Readiness & Facility Health\n\n"
            "Merchant financing readiness depends on consistent verified transaction history, "
            "healthy net operating cash flow, low refund/chargeback ratios, and zero overdue "
            "installments on existing credit facilities.\n\n"
            "## Human & Compliance Boundaries\n\n"
            "Credit underwriting decisions, disbursement approvals, and anomaly escalations "
            "are always governed by deterministic Java policies and human compliance review."
        ),
    ),
    KnowledgeDocumentInput(
        document_id="atlas-sop-action-approvals",
        scope="global",
        doc_type="sop_playbook",
        title="Action Proposals, Dry-Run Previews & Dual-Gate Approvals",
        source_uri="docs://atlashub/security/dual-gate-approvals",
        content=(
            "# Safe State-Changing Action Policy\n\n"
            "Atlas Intelligence separates read-only business analysis from write actions. "
            "Any operational mutation (such as drafting stock transfers, purchase orders, or "
            "repayment reminders) must produce an idempotent preview and obtain explicit user "
            "confirmation matching RBAC permissions."
        ),
    ),
)


async def seed_verified_knowledge(ingest_use_case: IngestKnowledgeDocumentUseCase) -> int:
    """Seeds canonical global AtlasHub documentation into the active knowledge store."""
    total_chunks = 0
    for doc in VERIFIED_ATLAS_DOCS:
        res = await ingest_use_case.execute(doc)
        total_chunks += res.chunk_count
    return total_chunks

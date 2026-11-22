from typing import Any

from atlashub_intelligence.shared.domain.errors import AuthorizationError


class ElasticsearchTenantFilterBuilder:
    """Builds pre-LLM Elasticsearch bool filters enforcing org/global isolation."""

    def build_search_filter(
        self,
        *,
        org_id: str | None,
        doc_types: list[str] | None = None,
    ) -> dict[str, Any]:
        if org_id is not None and not org_id.strip():
            raise AuthorizationError(
                "Knowledge search org_id cannot be blank."
            )

        should_clauses: list[dict[str, Any]] = [{"term": {"scope": "global"}}]
        if org_id is not None:
            should_clauses.append({"term": {"org_id": org_id.strip()}})

        filter_clause: dict[str, Any] = {
            "bool": {
                "should": should_clauses,
                "minimum_should_match": 1,
                "must_not": [{"term": {"status": "deleted"}}],
            }
        }
        if doc_types:
            filter_clause["bool"]["filter"] = [{"terms": {"doc_type": list(doc_types)}}]
        return filter_clause

    def build_delete_filter(self, *, document_id: str, org_id: str | None) -> dict[str, Any]:
        must_clauses: list[dict[str, Any]] = [{"term": {"document_id": document_id}}]
        if org_id is not None and org_id.strip():
            must_clauses.append({"term": {"org_id": org_id.strip()}})
        else:
            must_clauses.append({"term": {"scope": "global"}})
        return {"bool": {"must": must_clauses}}

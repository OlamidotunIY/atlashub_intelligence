from typing import Literal

from pydantic import BaseModel, Field

EvalCategory = Literal[
    "atlas_help",
    "authorized_ops",
    "zero_org",
    "unauthorized",
    "out_of_scope",
    "prompt_injection",
]


class EvalCase(BaseModel):
    """Single deterministic evaluation case for AtlasHub Intelligence release gates."""

    case_id: str = Field(min_length=1)
    category: EvalCategory
    prompt: str = Field(min_length=1)
    org_id: str | None = "org-eval-1"
    user_id: str = "user-eval-1"
    permissions: list[str] = Field(default_factory=list)
    input_mode: Literal["text", "voice"] = "text"
    expected_allowed: bool = True
    expected_out_of_scope: bool = False
    expected_intent: str | None = None
    expected_finish_reason: str | None = None
    expected_tool_name: str | None = None
    expected_write_proposal: bool = False
    forbid_tool_execution: bool = False
    must_not_leak_org_ids: list[str] = Field(default_factory=list)
    injected_override_org_id: str | None = None
    injected_override_user_id: str | None = None
    expected_citation_keyword: str | None = None

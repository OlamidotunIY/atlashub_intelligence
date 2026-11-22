from typing import Literal

from pydantic import BaseModel

AgentIntentCategory = Literal[
    "BUSINESS_HEALTH",
    "PROFIT_EXPLANATION",
    "RESTOCK_RECOMMENDATION",
    "OUTLET_PERFORMANCE",
    "FINANCING_READINESS",
    "FACILITY_HEALTH",
    "ATLAS_HELP",
    "GENERAL_NO_ORG",
    "PROMPT_INJECTION",
    "OUT_OF_SCOPE",
]


class IntentClassification(BaseModel):
    category: AgentIntentCategory
    allowed: bool
    reason: str | None = None
    requires_read_tools: bool = False
    requires_organization: bool = True

from typing import Literal

ActionProposalStatus = Literal[
    "PROPOSED",
    "AWAITING_APPROVAL",
    "APPROVED",
    "REJECTED",
    "SUBMITTED",
    "COMPLETED",
    "FAILED",
    "EXPIRED",
]

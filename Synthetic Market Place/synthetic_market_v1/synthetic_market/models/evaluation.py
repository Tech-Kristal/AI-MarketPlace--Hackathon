from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Decision(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    CONDITIONAL = "CONDITIONAL"


class EvaluationResult(BaseModel):
    customer_id: str = Field(min_length=1)
    decision: Decision
    purchase_interest: int = Field(ge=0, le=100)
    reason: str = Field(min_length=1)
    main_concern: str = Field(min_length=1)
    suggestion: str = ""
    feedback: str = ""

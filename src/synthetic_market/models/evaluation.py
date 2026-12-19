from pydantic import BaseModel, Field
from typing import Literal


class EvaluationResult(BaseModel):
    customer_id: str

    decision: Literal["ACCEPT", "REJECT", "CONDITIONAL"]

    purchase_interest: int = Field(ge=0, le=100)

    reason: str
    main_concern: str
    suggestion: str
    feedback: str

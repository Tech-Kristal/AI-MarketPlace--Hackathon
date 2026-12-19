from pydantic import BaseModel, Field


class Customer(BaseModel):
    customer_id: str
    age: int = Field(ge=13, le=100)
    occupation: str
    income_level: str
    budget: float = Field(gt=0)
    price_sensitivity: float = Field(ge=0, le=1)
    quality_priority: float = Field(ge=0, le=1)
    personality: str
    preferences: list[str]
# ge bhaneko greatest and le bhaneko lowest 
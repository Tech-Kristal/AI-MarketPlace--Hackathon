from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Personality(BaseModel):
    price_sensitivity: float = Field(ge=0.0, le=1.0)
    quality_priority: float = Field(ge=0.0, le=1.0)
    brand_loyalty: float = Field(ge=0.0, le=1.0)
    innovation_interest: float = Field(ge=0.0, le=1.0)


class Preferences(BaseModel):
    interests: list[str] = Field(default_factory=list)
    preferred_brands: list[str] = Field(default_factory=list)
    purchase_frequency: Literal["rare", "occasional", "frequent"]


class Customer(BaseModel):
    id: str = Field(pattern=r"^C\d{3,}$")
    name: str = Field(min_length=1)
    occupation: str = Field(min_length=1)
    income_level: Literal["low", "middle", "high"]
    budget: float = Field(gt=0)
    personality: Personality
    preferences: Preferences
    decision_style: str = Field(min_length=1)

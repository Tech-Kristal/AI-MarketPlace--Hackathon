
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_text(value: Any, limit: Optional[int] = None) -> str:
    text = " ".join(str(value or "").split())
    return text[:limit] if limit else text


def clean_list(value: Any, item_limit: int = 200, max_items: int = 30) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = value.replace("\n", ",").split(",")
    seen: list[str] = []
    for item in value:
        text = clean_text(item, item_limit)
        if text and text.lower() not in (s.lower() for s in seen):
            seen.append(text)
    return seen[:max_items]


class IncomeLevel(str, Enum):
    LOW = "low"
    MIDDLE = "middle"
    HIGH = "high"


class Verdict(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    CONDITIONAL = "CONDITIONAL"


class EvaluationStatus(str, Enum):
    OK = "ok"
    ERROR = "error"


class SimulationStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ProviderMode(str, Enum):
    AUTO = "auto"
    GEMINI = "gemini"
    MOCK = "mock"


class Population(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=100)
    seed: int = Field(ge=0, le=2**31 - 1)
    size: int = Field(ge=1, le=5000)
    created_at: str = Field(default_factory=utc_now)

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, v: Any) -> str:
        return clean_text(v, 100)


class Customer(BaseModel):
    id: str = Field(default_factory=new_id)
    population_id: str = ""
    position: int = 0
    name: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=18, le=100)
    occupation: str = Field(min_length=1, max_length=80)
    income_level: IncomeLevel
    budget: float = Field(ge=0, le=1_000_000_000)
    price_sensitivity: float = Field(ge=0.0, le=1.0)
    quality_priority: float = Field(ge=0.0, le=1.0)
    personality: str = Field(min_length=1, max_length=200)
    preferences: list[str] = Field(default_factory=list)

    @field_validator("name", "occupation", "personality", mode="before")
    @classmethod
    def _clean(cls, v: Any) -> str:
        return clean_text(v, 200)

    @field_validator("preferences", mode="before")
    @classmethod
    def _clean_prefs(cls, v: Any) -> list[str]:
        return clean_list(v)

    def segment(self) -> str:
        return f"{self.income_level.value.title()} income · {self.sensitivity_band()}"

    def sensitivity_band(self) -> str:
        if self.price_sensitivity >= 0.66:
            return "Price-sensitive"
        if self.price_sensitivity <= 0.33:
            return "Price-tolerant"
        return "Value-balanced"


class Product(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="General", min_length=1, max_length=60)
    description: str = Field(default="", max_length=1000)
    price: float = Field(gt=0, le=1_000_000_000)
    quality: int = Field(default=50, ge=0, le=100)
    features: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)

    @field_validator("name", "category", mode="before")
    @classmethod
    def _clean(cls, v: Any) -> str:
        return clean_text(v, 100)

    @field_validator("description", mode="before")
    @classmethod
    def _clean_desc(cls, v: Any) -> str:
        return clean_text(v, 1000)

    @field_validator("features", mode="before")
    @classmethod
    def _clean_features(cls, v: Any) -> list[str]:
        return clean_list(v)

    @field_validator("price", mode="before")
    @classmethod
    def _round_price(cls, v: Any) -> Any:
        try:
            return round(float(v), 2)
        except (TypeError, ValueError):
            return v

    def with_price(self, price: float) -> "Product":
        return self.model_copy(update={"price": round(price, 2)})


class EvaluationResult(BaseModel):
    """The structured answer returned by an AI provider for one customer."""

    verdict: Verdict
    purchase_interest: int = Field(ge=0, le=100)
    reason: str = Field(min_length=1, max_length=1000)
    main_concern: str = Field(default="None", max_length=300)
    suggestion: str = Field(default="", max_length=500)
    feedback: str = Field(default="", max_length=1000)

    @field_validator("verdict", mode="before")
    @classmethod
    def _verdict(cls, v: Any) -> Any:
        if isinstance(v, Enum):
            v = v.value
        return v.strip().upper() if isinstance(v, str) else v

    @field_validator("purchase_interest", mode="before")
    @classmethod
    def _interest(cls, v: Any) -> Any:
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return int(round(min(100, max(0, v))))
        return v

    @field_validator("reason", "main_concern", "suggestion", "feedback", mode="before")
    @classmethod
    def _text(cls, v: Any) -> str:
        return clean_text(v, 1000)


class Simulation(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=150)
    product_id: Optional[str] = None
    product_name: str
    product_price: float = Field(gt=0)
    product_snapshot: dict[str, Any] = Field(default_factory=dict)
    population_id: str
    experiment_id: Optional[str] = None
    provider: str
    status: SimulationStatus = SimulationStatus.RUNNING
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    message: str = ""
    created_at: str = Field(default_factory=utc_now)
    completed_at: Optional[str] = None


class Evaluation(BaseModel):
    simulation_id: str
    customer_id: str
    status: EvaluationStatus
    verdict: Optional[Verdict] = None
    purchase_interest: Optional[int] = None
    reason: str = ""
    main_concern: str = ""
    suggestion: str = ""
    feedback: str = ""
    error: Optional[str] = None
    created_at: str = Field(default_factory=utc_now)


class Experiment(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=150)
    product_id: Optional[str] = None
    product_name: str
    population_id: str
    provider: str
    prices: list[float] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)

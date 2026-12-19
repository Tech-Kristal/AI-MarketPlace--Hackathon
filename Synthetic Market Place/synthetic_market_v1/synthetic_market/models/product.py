from __future__ import annotations

from typing import Union

from pydantic import BaseModel, Field

FeatureValue = Union[str, bool, int, float]


class Product(BaseModel):
    product_id: str = Field(pattern=r"^P\d{3,}$")
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    price: float = Field(gt=0)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    features: dict[str, FeatureValue] = Field(default_factory=dict)
    target_audience: list[str] = Field(default_factory=list)
    description: str = ""

    # Extended optional metadata for GUI product authoring & provenance tracking.
    # Defaults preserve full compatibility with existing JSON files and DB records.
    brand: str = ""
    quality_description: str = ""
    material: str = ""
    durability: str = ""
    warranty: str = ""
    specifications: dict[str, FeatureValue] = Field(default_factory=dict)
    notes: str = ""
    image_paths: list[str] = Field(default_factory=list)
    source_url: str = ""
    field_sources: dict[str, str] = Field(default_factory=dict)

    def with_price(self, price: float) -> "Product":
        """Return a copy at a different price, used for price experiments."""
        if price <= 0:
            raise ValueError("Price must be positive")
        return self.model_copy(update={"price": price})

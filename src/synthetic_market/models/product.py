from pydantic import BaseModel, Field


class Product(BaseModel):
    product_id: str
    name: str
    category: str
    description: str
    price: float = Field(gt=0)
    currency: str = "USD"

from pathlib import Path

import pytest
from pydantic import ValidationError

from engine.product_loader import load_product_file
from models.product import Product

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "products" / "sample_product.json"


def base_product(**overrides):
    data = {"product_id": "P001", "name": "Test", "category": "Misc", "price": 10}
    data.update(overrides)
    return data


def test_sample_product_loads():
    product = load_product_file(SAMPLE)
    assert product.product_id == "P001"
    assert product.price == 80


def test_rejects_non_positive_price():
    with pytest.raises(ValidationError):
        Product.model_validate(base_product(price=0))


def test_rejects_bad_product_id():
    with pytest.raises(ValidationError):
        Product.model_validate(base_product(product_id="X1"))


def test_with_price_returns_copy_and_leaves_original_unchanged():
    original = Product.model_validate(base_product())
    cheaper = original.with_price(7)
    assert cheaper.price == 7
    assert original.price == 10


def test_with_price_rejects_non_positive():
    with pytest.raises(ValueError):
        Product.model_validate(base_product()).with_price(0)


def test_missing_product_file_raises(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        load_product_file(tmp_path / "nope.json")

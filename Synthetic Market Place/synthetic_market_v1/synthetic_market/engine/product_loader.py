from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from models.product import Product


def load_product_file(path: Path) -> Product:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Product file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    try:
        return Product.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"Invalid product in {path}: {exc.errors()[0]['msg']}") from exc

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from models.customer import Customer


def load_population(path: Path) -> list[Customer]:
    """Read a JSON file (a list, or an object with a "customers" key) into validated Customers."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Customer file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if isinstance(raw, dict):
        raw = raw.get("customers")
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path} must contain a non-empty list of customers")

    customers: list[Customer] = []
    for index, item in enumerate(raw):
        try:
            customers.append(Customer.model_validate(item))
        except ValidationError as exc:
            message = exc.errors()[0]["msg"]
            raise ValueError(f"Customer #{index} in {path} is invalid: {message}") from exc

    check_unique_ids(customers)
    return customers


def save_population(customers: list[Customer], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [customer.model_dump() for customer in customers]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def check_unique_ids(customers: list[Customer]) -> None:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for customer in customers:
        (duplicates if customer.id in seen else seen).add(customer.id)
    if duplicates:
        raise ValueError(f"Duplicate customer IDs: {sorted(duplicates)}")

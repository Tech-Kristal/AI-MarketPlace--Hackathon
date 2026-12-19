import json

import pytest
from pydantic import ValidationError

from engine.customer_loader import check_unique_ids, load_population, save_population
from engine.population import generate_population
from models.customer import Customer


def test_generates_requested_count_with_unique_ids():
    customers = generate_population(200, seed=42)
    assert len(customers) == 200
    assert len({c.id for c in customers}) == 200


def test_no_identical_personality_profiles():
    customers = generate_population(300, seed=1)
    signatures = {tuple(c.personality.model_dump().values()) for c in customers}
    assert len(signatures) == 300


def test_same_seed_is_reproducible():
    a = [c.model_dump() for c in generate_population(50, seed=7)]
    b = [c.model_dump() for c in generate_population(50, seed=7)]
    assert a == b


def test_different_seed_changes_population():
    a = generate_population(20, seed=1)[0].model_dump()
    b = generate_population(20, seed=2)[0].model_dump()
    assert a != b


@pytest.mark.parametrize("count", [0, 501])
def test_population_size_limits(count):
    with pytest.raises(ValueError):
        generate_population(count)


def test_invalid_personality_value_rejected():
    customer = generate_population(1)[0].model_dump()
    customer["personality"]["price_sensitivity"] = 1.5
    with pytest.raises(ValidationError):
        Customer.model_validate(customer)


def test_population_round_trips_through_json(tmp_path):
    customers = generate_population(10, seed=3)
    path = save_population(customers, tmp_path / "pop.json")
    loaded = load_population(path)
    assert [c.model_dump() for c in loaded] == [c.model_dump() for c in customers]


def test_loader_rejects_duplicate_ids(tmp_path):
    data = [c.model_dump() for c in generate_population(2, seed=5)]
    data[1]["id"] = data[0]["id"]
    path = tmp_path / "dup.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Duplicate"):
        load_population(path)


def test_loader_reports_missing_file(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        load_population(tmp_path / "missing.json")


def test_check_unique_ids_accepts_unique():
    check_unique_ids(generate_population(5, seed=9))

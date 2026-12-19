import sqlite3

import pytest

from database.db import connect
from database.repository import Repository
from engine.population import generate_population
from models.evaluation import Decision, EvaluationResult
from models.product import Product


@pytest.fixture
def repo():
    return Repository(connect(":memory:"))


def product():
    return Product.model_validate({"product_id": "P009", "name": "Lamp", "category": "Home", "price": 25})


def test_product_round_trip(repo):
    repo.upsert_product(product())
    assert repo.get_product("P009").name == "Lamp"
    assert repo.get_product("P404") is None


def test_upsert_updates_existing_product(repo):
    repo.upsert_product(product())
    repo.upsert_product(product().with_price(30))
    assert repo.get_product("P009").price == 30
    assert len(repo.list_products()) == 1


def test_foreign_key_blocks_simulation_for_unknown_product(repo):
    with pytest.raises(sqlite3.IntegrityError):
        repo.create_simulation(product_id="P404", experiment_id=None,
                               provider="mock", price=1, population_size=1)


def test_save_group_is_idempotent(repo):
    repo.upsert_product(product())
    sim = repo.create_simulation(product_id="P009", experiment_id=None,
                                 provider="mock", price=25, population_size=1)
    customers = {c.id: c for c in generate_population(1, seed=2)}
    cid = next(iter(customers))
    ev = EvaluationResult(customer_id=cid, decision=Decision.ACCEPT, purchase_interest=80,
                          reason="r", main_concern="m")
    assert repo.save_group(sim, customers, {cid: ev}, {}) == 1
    assert repo.save_group(sim, customers, {cid: ev}, {}) == 0


def test_failed_rows_are_stored_with_error(repo):
    repo.upsert_product(product())
    sim = repo.create_simulation(product_id="P009", experiment_id=None,
                                 provider="mock", price=25, population_size=1)
    customers = {c.id: c for c in generate_population(1, seed=3)}
    cid = next(iter(customers))
    repo.save_group(sim, customers, {}, {cid: "timeout"})
    row = repo.rows_for_simulation(sim)[0]
    assert row["status"] == "failed"
    assert row["error"] == "timeout"


def test_invalid_decision_rejected_by_database(repo):
    repo.upsert_product(product())
    sim = repo.create_simulation(product_id="P009", experiment_id=None,
                                 provider="mock", price=25, population_size=1)
    with pytest.raises(sqlite3.IntegrityError):
        repo._conn.execute(
            "INSERT INTO evaluations (simulation_id, customer_id, status, decision) VALUES (?, 'C1', 'ok', 'MAYBE')",
            (sim,),
        )


def test_experiment_get_or_create_is_stable(repo):
    repo.upsert_product(product())
    first = repo.get_or_create_experiment("P009", "cheap", 20)
    second = repo.get_or_create_experiment("P009", "cheap", 20)
    assert first == second

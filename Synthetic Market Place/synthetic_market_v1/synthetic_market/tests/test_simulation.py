import json
import math
import threading

import pytest

from ai.mock_provider import MockProvider
from ai.provider import AIProvider, PermanentProviderError, TransientProviderError
from database.db import connect
from database.repository import Repository
from engine.experiment import run_experiment
from engine.population import generate_population
from engine.simulation import run_simulation
from models.product import Product

PRODUCT = Product.model_validate(
    {"product_id": "P001", "name": "SoundX Pro", "category": "Electronics", "price": 80}
)
NO_SLEEP = lambda _seconds: None  # keeps retry tests fast


class CountingProvider(AIProvider):
    """Wraps another provider and counts calls and batch sizes."""

    name = "counting"

    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    def evaluate_batch(self, product, customers):
        self.calls.append(len(customers))
        return self.inner.evaluate_batch(product, customers)


class DropsCustomer(AIProvider):
    """Always omits one specific customer, simulating an incomplete model answer."""

    name = "drops"

    def __init__(self, drop_id):
        self.drop_id = drop_id
        self.inner = MockProvider()

    def evaluate_batch(self, product, customers):
        kept = [c for c in customers if c.id != self.drop_id]
        return self.inner.evaluate_batch(product, kept)


class FailsOnceThenWorks(AIProvider):
    name = "flaky"

    def __init__(self):
        self.inner = MockProvider()
        self.failed = False

    def evaluate_batch(self, product, customers):
        if not self.failed:
            self.failed = True
            raise TransientProviderError("simulated timeout")
        return self.inner.evaluate_batch(product, customers)


class BrokenJsonOnBigBatches(AIProvider):
    """Returns invalid JSON for batches larger than 2, forcing the engine to split."""

    name = "broken"

    def __init__(self):
        self.inner = MockProvider()

    def evaluate_batch(self, product, customers):
        if len(customers) > 2:
            return "this is not json"
        return self.inner.evaluate_batch(product, customers)


class AlwaysPermanent(AIProvider):
    name = "bad-key"

    def evaluate_batch(self, product, customers):
        raise PermanentProviderError("bad key")


def assert_complete(outcome, customers):
    ids = {c.id for c in customers}
    assert set(outcome.evaluations) | set(outcome.failed) == ids
    assert not (set(outcome.evaluations) & set(outcome.failed))


def test_mock_run_evaluates_every_customer():
    customers = generate_population(200, seed=42)
    outcome = run_simulation(MockProvider(), PRODUCT, customers,
                             batch_size=5, max_workers=3, max_retries=2, sleep=NO_SLEEP)
    assert len(outcome.evaluations) == 200
    assert outcome.failed == {}
    assert_complete(outcome, customers)


def test_batching_uses_expected_number_of_requests():
    customers = generate_population(23, seed=4)
    provider = CountingProvider(MockProvider())
    run_simulation(provider, PRODUCT, customers, batch_size=5, max_workers=2, max_retries=0, sleep=NO_SLEEP)
    assert len(provider.calls) == math.ceil(23 / 5)
    assert sum(provider.calls) == 23


def test_mock_produces_mixed_decisions():
    customers = generate_population(200, seed=42)
    outcome = run_simulation(MockProvider(), PRODUCT, customers,
                             batch_size=10, max_workers=2, max_retries=0, sleep=NO_SLEEP)
    decisions = {ev.decision.value for ev in outcome.evaluations.values()}
    assert len(decisions) >= 2


def test_transient_error_is_retried_and_recovers():
    customers = generate_population(4, seed=8)
    outcome = run_simulation(FailsOnceThenWorks(), PRODUCT, customers,
                             batch_size=4, max_workers=1, max_retries=2, sleep=NO_SLEEP)
    assert len(outcome.evaluations) == 4
    assert any("timeout" in e for e in outcome.errors)


def test_missing_customer_is_isolated_and_recorded_as_failed():
    customers = generate_population(6, seed=11)
    outcome = run_simulation(DropsCustomer("C003"), PRODUCT, customers,
                             batch_size=6, max_workers=1, max_retries=1, sleep=NO_SLEEP)
    assert set(outcome.failed) == {"C003"}
    assert len(outcome.evaluations) == 5
    assert_complete(outcome, customers)


def test_invalid_batches_are_split_until_they_succeed():
    customers = generate_population(8, seed=12)
    outcome = run_simulation(BrokenJsonOnBigBatches(), PRODUCT, customers,
                             batch_size=8, max_workers=1, max_retries=0, sleep=NO_SLEEP)
    assert len(outcome.evaluations) == 8
    assert outcome.failed == {}


def test_permanent_error_stops_run():
    customers = generate_population(5, seed=13)
    with pytest.raises(PermanentProviderError):
        run_simulation(AlwaysPermanent(), PRODUCT, customers,
                       batch_size=2, max_workers=2, max_retries=1, sleep=NO_SLEEP)


def test_cancel_before_start_marks_everyone_cancelled():
    customers = generate_population(10, seed=14)
    event = threading.Event()
    event.set()
    outcome = run_simulation(MockProvider(), PRODUCT, customers, batch_size=5,
                             max_workers=2, max_retries=0, cancel_event=event, sleep=NO_SLEEP)
    assert set(outcome.cancelled_ids) == {c.id for c in customers}
    assert outcome.evaluations == {}


def test_empty_population_rejected():
    with pytest.raises(ValueError):
        run_simulation(MockProvider(), PRODUCT, [], batch_size=5, max_workers=1, max_retries=0)


def test_experiment_saves_results_and_prevents_duplicates(tmp_path):
    repo = Repository(connect(":memory:"))
    repo.upsert_product(PRODUCT)
    customers = generate_population(12, seed=21)
    result = run_experiment(repo, MockProvider(), PRODUCT, customers, mode="mock",
                            batch_size=4, max_workers=2, max_retries=0,
                            experiment_name="80 USD", sleep=NO_SLEEP)
    rows = repo.rows_for_simulation(result.simulation_id)
    assert len(rows) == 12
    assert result.status == "completed"

    # Saving the same group again must not create duplicate evaluation rows.
    by_id = {c.id: c for c in customers}
    inserted = repo.save_group(result.simulation_id, by_id,
                               result.outcome.evaluations, result.outcome.failed)
    assert inserted == 0
    assert len(repo.rows_for_simulation(result.simulation_id)) == 12

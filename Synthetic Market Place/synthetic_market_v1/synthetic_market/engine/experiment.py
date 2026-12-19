from __future__ import annotations

import threading
from dataclasses import dataclass
from collections.abc import Callable

from ai.provider import AIProvider, PermanentProviderError
from database.repository import Repository
from engine.simulation import SimulationOutcome, run_simulation
from models.customer import Customer
from models.product import Product


@dataclass
class ExperimentResult:
    simulation_id: int
    status: str
    outcome: SimulationOutcome


def run_experiment(
    repo: Repository,
    provider: AIProvider,
    product: Product,
    customers: list[Customer],
    *,
    mode: str,
    batch_size: int,
    max_workers: int,
    max_retries: int,
    experiment_name: str | None = None,
    cancel_event: threading.Event | None = None,
    progress: Callable[[int, int], None] | None = None,
    sleep=None,
) -> ExperimentResult:
    experiment_id = None
    if experiment_name:
        experiment_id = repo.get_or_create_experiment(product.product_id, experiment_name, product.price)

    sim_id = repo.create_simulation(
        product_id=product.product_id,
        experiment_id=experiment_id,
        provider=mode,
        price=product.price,
        population_size=len(customers),
    )
    customers_by_id = {c.id: c for c in customers}
    done = 0

    def save_progress(group) -> None:
        nonlocal done
        # Saved per batch, so an interruption keeps all completed work.
        repo.save_group(sim_id, customers_by_id, group.evaluations, group.failed)
        done += len(group.evaluations) + len(group.failed)
        if progress:
            progress(done, len(customers))

    kwargs = {"sleep": sleep} if sleep else {}
    try:
        outcome = run_simulation(
            provider, product, customers,
            batch_size=batch_size, max_workers=max_workers, max_retries=max_retries,
            cancel_event=cancel_event, on_group_done=save_progress, **kwargs,
        )
    except PermanentProviderError:
        repo.finish_simulation(sim_id, "failed")
        raise
    except BaseException:
        repo.finish_simulation(sim_id, "interrupted")
        raise

    status = "cancelled" if outcome.cancelled_ids else "completed"
    repo.finish_simulation(sim_id, status)
    return ExperimentResult(simulation_id=sim_id, status=status, outcome=outcome)

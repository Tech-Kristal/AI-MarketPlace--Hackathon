from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Optional

from .config import Settings
from .database import Database
from .models import (
    Customer,
    Evaluation,
    EvaluationStatus,
    Experiment,
    Population,
    Product,
    Simulation,
    SimulationStatus,
    utc_now,
)
from .population import create_population
from .providers import Provider, ProviderError

log = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]
MAX_PRICE_POINTS = 25
MAX_ERROR_LENGTH = 300


def parse_price_list(text: str) -> list[float]:
    """Parse '9.99, 12.49; 14.99' into a sorted list of unique positive prices."""
    parts = [p.strip() for p in text.replace(";", ",").split(",") if p.strip()]
    if not parts:
        raise ValueError("Enter at least one price, for example: 9.99, 12.49, 14.99.")
    prices: set[float] = set()
    for part in parts:
        try:
            value = round(float(part), 2)
        except ValueError:
            raise ValueError(f"'{part}' is not a valid price.") from None
        if not (0 < value <= 1_000_000_000):
            raise ValueError(f"Prices must be greater than zero (got {part}).")
        prices.add(value)
    if len(prices) > MAX_PRICE_POINTS:
        raise ValueError(f"Use at most {MAX_PRICE_POINTS} distinct prices per experiment.")
    return sorted(prices)


class SimulationService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    # ----- populations --------------------------------------------------------
    def create_population(self, name: str, size: int, seed: int) -> Population:
        population, customers = create_population(name, size, seed)
        self.db.save_population(population, customers)
        log.info("Created population %s with %d customers", population.id, len(customers))
        return population

    # ----- simulations --------------------------------------------------------
    def run_simulation(
        self,
        product: Product,
        population_id: str,
        provider: Provider,
        *,
        name: Optional[str] = None,
        progress: Optional[ProgressCallback] = None,
        cancel: Optional[threading.Event] = None,
    ) -> Simulation:
        customers = self._load_customers(population_id)
        sim, _ = self._run(product, population_id, customers, provider, name, progress, cancel, None)
        return sim

    def run_price_experiment(
        self,
        name: str,
        product: Product,
        population_id: str,
        prices: list[float],
        provider: Provider,
        *,
        progress: Optional[ProgressCallback] = None,
        cancel: Optional[threading.Event] = None,
    ) -> Experiment:
        if not prices:
            raise ValueError("An experiment needs at least one price.")
        customers = self._load_customers(population_id)
        cancel = cancel or threading.Event()
        experiment = Experiment(
            name=name,
            product_id=product.id,
            product_name=product.name,
            population_id=population_id,
            provider=provider.name,
            prices=prices,
        )
        self.db.save_experiment(experiment)

        n = len(customers)
        for index, price in enumerate(prices):
            if cancel.is_set():
                break

            def sub_progress(done: int, _total: int, index: int = index) -> None:
                if progress:
                    progress(index * n + done, len(prices) * n)

            variant = product.with_price(price)
            _, fatal = self._run(
                variant,
                population_id,
                customers,
                provider,
                f"{name} @ {price:.2f}",
                sub_progress,
                cancel,
                experiment.id,
            )
            if fatal:
                log.warning("Stopping experiment %s after a fatal provider error", experiment.id)
                break
        return experiment

    # ----- internals ----------------------------------------------------------
    def _load_customers(self, population_id: str) -> list[Customer]:
        if self.db.get_population(population_id) is None:
            raise ValueError("The selected population does not exist.")
        customers = self.db.get_customers(population_id)
        if not customers:
            raise ValueError("The selected population has no customers.")
        return customers

    def _run(
        self,
        product: Product,
        population_id: str,
        customers: list[Customer],
        provider: Provider,
        name: Optional[str],
        progress: Optional[ProgressCallback],
        cancel: Optional[threading.Event],
        experiment_id: Optional[str],
    ) -> tuple[Simulation, bool]:
        cancel = cancel or threading.Event()
        abort = threading.Event()
        sim = Simulation(
            name=name or f"{product.name} @ {product.price:.2f}",
            product_id=product.id,
            product_name=product.name,
            product_price=product.price,
            product_snapshot=product.model_dump(mode="json"),
            population_id=population_id,
            experiment_id=experiment_id,
            provider=provider.name,
            status=SimulationStatus.RUNNING,
            total=len(customers),
        )
        self.db.create_simulation(sim)

        total = len(customers)
        done = succeeded = failed = 0
        fatal_message = ""
        workers = max(1, min(self.settings.max_workers, total))
        executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="evaluate")
        try:
            futures = [
                executor.submit(self._evaluate_one, sim.id, provider, product, c, cancel, abort)
                for c in customers
            ]
            for future in as_completed(futures):
                evaluation, fatal = future.result()
                if evaluation is None:  # skipped because of cancel/abort
                    continue
                self.db.save_evaluation(evaluation)
                done += 1
                if evaluation.status is EvaluationStatus.OK:
                    succeeded += 1
                else:
                    failed += 1
                if fatal:
                    fatal_message = evaluation.error or "Provider stopped the run."
                    abort.set()
                if progress:
                    progress(done, total)
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

        sim.succeeded = succeeded
        sim.failed = failed
        sim.completed_at = utc_now()
        if cancel.is_set():
            sim.status = SimulationStatus.CANCELLED
            sim.message = f"Cancelled after {done} of {total} customers."
        elif fatal_message:
            sim.status = SimulationStatus.PARTIAL if succeeded else SimulationStatus.FAILED
            sim.message = fatal_message
        elif succeeded == 0:
            sim.status = SimulationStatus.FAILED
            sim.message = "No customer could be evaluated."
        elif failed:
            sim.status = SimulationStatus.PARTIAL
            sim.message = f"{failed} customer evaluation(s) failed; successful results were kept."
        else:
            sim.status = SimulationStatus.COMPLETED
        self.db.update_simulation(sim)
        log.info("Simulation %s finished: %s (%d ok, %d failed)", sim.id, sim.status.value, succeeded, failed)
        return sim, bool(fatal_message)

    def _evaluate_one(
        self,
        simulation_id: str,
        provider: Provider,
        product: Product,
        customer: Customer,
        cancel: threading.Event,
        abort: threading.Event,
    ) -> tuple[Optional[Evaluation], bool]:
        attempts = self.settings.max_retries + 1
        last_error = "Unknown error."
        for attempt in range(1, attempts + 1):
            if cancel.is_set() or abort.is_set():
                return None, False
            try:
                result = provider.evaluate(product, customer)
                return (
                    Evaluation(
                        simulation_id=simulation_id,
                        customer_id=customer.id,
                        status=EvaluationStatus.OK,
                        verdict=result.verdict,
                        purchase_interest=result.purchase_interest,
                        reason=result.reason,
                        main_concern=result.main_concern,
                        suggestion=result.suggestion,
                        feedback=result.feedback,
                    ),
                    False,
                )
            except ProviderError as exc:
                last_error = str(exc)
                if exc.fatal:
                    abort.set()  # stop other workers immediately, not after the main thread notices
                    return self._error(simulation_id, customer, last_error), True
                if not exc.retryable or attempt == attempts:
                    break
                cancel.wait(min(8.0, 0.5 * 2**attempt))  # backoff, wakes early on cancel
            except Exception as exc:  # keep the run alive for every other customer
                log.exception("Unexpected failure evaluating customer %s", customer.id)
                last_error = f"Unexpected error ({type(exc).__name__})."
                break
        return self._error(simulation_id, customer, last_error), False

    @staticmethod
    def _error(simulation_id: str, customer: Customer, message: str) -> Evaluation:
        return Evaluation(
            simulation_id=simulation_id,
            customer_id=customer.id,
            status=EvaluationStatus.ERROR,
            error=message[:MAX_ERROR_LENGTH],
        )

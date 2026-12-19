from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from ai.provider import AIProvider, RateLimitError, TransientProviderError, PermanentProviderError
from ai.response_parser import parse_batch_response
from models.customer import Customer
from models.evaluation import EvaluationResult
from models.product import Product

log = logging.getLogger(__name__)
SleepFn = Callable[[float], None]


@dataclass
class GroupOutcome:
    """Result of evaluating one batch (and any sub-batches created by splitting)."""

    evaluations: dict[str, EvaluationResult] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # customer_id -> last error message
    cancelled_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class SimulationOutcome:
    requested: int
    evaluations: dict[str, EvaluationResult] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)
    cancelled_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def absorb(self, group: GroupOutcome) -> None:
        self.evaluations.update(group.evaluations)
        self.failed.update(group.failed)
        self.cancelled_ids.extend(group.cancelled_ids)
        self.errors.extend(group.errors)

    def check_complete(self, customer_ids: list[str]) -> None:
        """Verify each requested customer is accounted for exactly once."""
        buckets = [set(self.evaluations), set(self.failed), set(self.cancelled_ids)]
        total = sum(len(b) for b in buckets)
        accounted = set().union(*buckets)
        if total != len(customer_ids) or accounted != set(customer_ids):
            raise RuntimeError(
                f"Simulation bookkeeping error: expected {len(customer_ids)} customers, "
                f"accounted for {total}"
            )


def _cancelled(event: threading.Event | None) -> bool:
    return event is not None and event.is_set()


def evaluate_group(
    provider: AIProvider,
    product: Product,
    customers: list[Customer],
    *,
    max_retries: int,
    cancel_event: threading.Event | None = None,
    sleep: SleepFn = time.sleep,
) -> GroupOutcome:
    """Evaluate one batch. Retries missing customers, then splits the batch if needed."""
    out = GroupOutcome()
    pending = list(customers)
    last_error = "no valid evaluation returned"

    for attempt in range(max_retries + 1):
        if not pending or _cancelled(cancel_event):
            break
        try:
            raw = provider.evaluate_batch(product, pending)
        except RateLimitError as exc:
            last_error = str(exc)
            out.errors.append(last_error)
            sleep(min(2 ** (attempt + 2), 60))  # longer backoff for rate limits
            continue
        except TransientProviderError as exc:
            last_error = str(exc)
            out.errors.append(last_error)
            sleep(2**attempt)
            continue

        parsed, problems = parse_batch_response(raw, [c.id for c in pending])
        out.evaluations.update(parsed)
        out.errors.extend(problems)
        if problems:
            last_error = problems[-1]
        pending = [c for c in pending if c.id not in out.evaluations]

    if _cancelled(cancel_event):
        out.cancelled_ids.extend(c.id for c in pending)
        return out

    if len(pending) > 1:
        # Split: smaller batches are more reliable for the model to answer completely.
        middle = len(pending) // 2
        for half in (pending[:middle], pending[middle:]):
            sub = evaluate_group(
                provider, product, half,
                max_retries=max_retries, cancel_event=cancel_event, sleep=sleep,
            )
            out.evaluations.update(sub.evaluations)
            out.failed.update(sub.failed)
            out.cancelled_ids.extend(sub.cancelled_ids)
            out.errors.extend(sub.errors)
    elif pending:
        log.warning("Customer %s could not be evaluated: %s", pending[0].id, last_error)
        out.failed[pending[0].id] = last_error

    return out


def run_simulation(
    provider: AIProvider,
    product: Product,
    customers: list[Customer],
    *,
    batch_size: int,
    max_workers: int,
    max_retries: int,
    cancel_event: threading.Event | None = None,
    on_group_done: Callable[[GroupOutcome], None] | None = None,
    sleep: SleepFn = time.sleep,
) -> SimulationOutcome:
    """Run every customer through the provider with bounded concurrency.

    `on_group_done` runs on the calling thread as each batch finishes, so the caller
    can save progress incrementally. SQLite connections are therefore used from one thread only.
    """
    if not customers:
        raise ValueError("Population is empty")
    ids = [c.id for c in customers]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate customer IDs in population")
    if batch_size < 1 or max_workers < 1:
        raise ValueError("batch_size and max_workers must be at least 1")

    stop = cancel_event or threading.Event()
    batches = [customers[i:i + batch_size] for i in range(0, len(customers), batch_size)]
    outcome = SimulationOutcome(requested=len(customers))
    pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="sim")
    try:
        futures = [
            pool.submit(evaluate_group, provider, product, batch,
                        max_retries=max_retries, cancel_event=stop, sleep=sleep)
            for batch in batches
        ]
        for future in as_completed(futures):
            group = future.result()  # re-raises permanent errors from worker threads
            outcome.absorb(group)
            if on_group_done:
                on_group_done(group)
    except BaseException:
        stop.set()  # stop queued batches from starting new work
        raise
    finally:
        pool.shutdown(wait=True)

    outcome.check_complete(ids)
    return outcome

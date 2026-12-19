"""Analytics over simulation results, built on pandas."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Optional

import pandas as pd

from .models import Customer, Evaluation, Simulation

VERDICTS = ("ACCEPT", "CONDITIONAL", "REJECT")
INTEREST_BINS = [0, 20, 40, 60, 80, 101]
INTEREST_LABELS = ["0-19", "20-39", "40-59", "60-79", "80-100"]

FRAME_COLUMNS = [
    "customer_id", "customer", "age", "occupation", "income", "budget", "price_sensitivity",
    "quality_priority", "segment", "sensitivity_band", "status", "verdict", "purchase_interest",
    "main_concern", "suggestion", "reason", "feedback", "error",
]


def evaluations_frame(evaluations: Iterable[Evaluation], customers: Iterable[Customer]) -> pd.DataFrame:
    """Join evaluations with customer attributes into one flat table."""
    by_id = {c.id: c for c in customers}
    rows: list[dict[str, Any]] = []
    for ev in evaluations:
        c: Optional[Customer] = by_id.get(ev.customer_id)
        rows.append(
            {
                "customer_id": ev.customer_id,
                "customer": c.name if c else "(removed)",
                "age": c.age if c else None,
                "occupation": c.occupation if c else None,
                "income": c.income_level.value.title() if c else None,
                "budget": c.budget if c else None,
                "price_sensitivity": c.price_sensitivity if c else None,
                "quality_priority": c.quality_priority if c else None,
                "segment": c.segment() if c else None,
                "sensitivity_band": c.sensitivity_band() if c else None,
                "status": ev.status.value,
                "verdict": ev.verdict.value if ev.verdict else None,
                "purchase_interest": ev.purchase_interest,
                "main_concern": ev.main_concern or None,
                "suggestion": ev.suggestion or None,
                "reason": ev.reason or None,
                "feedback": ev.feedback or None,
                "error": ev.error,
            }
        )
    frame = pd.DataFrame(rows, columns=FRAME_COLUMNS)
    frame["purchase_interest"] = pd.to_numeric(frame["purchase_interest"], errors="coerce")
    return frame


def _ok(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[frame["status"] == "ok"]


def _rate(part: pd.DataFrame, whole: int, verdict: str) -> float:
    return round(float((part["verdict"] == verdict).sum()) / whole * 100, 1) if whole else 0.0


def summarize(simulation: Simulation, frame: pd.DataFrame) -> dict[str, Any]:
    ok = _ok(frame)
    n = len(ok)
    concerns = ok["main_concern"].dropna().value_counts().head(5)
    return {
        "total": simulation.total,
        "evaluated": n,
        "failed": int((frame["status"] == "error").sum()),
        "accept_rate": _rate(ok, n, "ACCEPT"),
        "conditional_rate": _rate(ok, n, "CONDITIONAL"),
        "reject_rate": _rate(ok, n, "REJECT"),
        "avg_interest": round(float(ok["purchase_interest"].mean()), 1) if n else None,
        "median_interest": float(ok["purchase_interest"].median()) if n else None,
        "top_concerns": [(str(k), int(v)) for k, v in concerns.items()],
    }


def verdict_counts(frame: pd.DataFrame) -> dict[str, int]:
    ok = _ok(frame)
    counts = ok["verdict"].value_counts()
    return {v: int(counts.get(v, 0)) for v in VERDICTS}


def interest_histogram(frame: pd.DataFrame) -> list[tuple[str, int]]:
    ok = _ok(frame).dropna(subset=["purchase_interest"])
    if ok.empty:
        return [(label, 0) for label in INTEREST_LABELS]
    binned = pd.cut(ok["purchase_interest"], bins=INTEREST_BINS, labels=INTEREST_LABELS, right=False)
    counts = binned.value_counts().reindex(INTEREST_LABELS, fill_value=0)
    return [(label, int(counts[label])) for label in INTEREST_LABELS]


BREAKDOWN_FIELDS = {
    "Segment": "segment",
    "Income level": "income",
    "Price sensitivity": "sensitivity_band",
}


def breakdown(frame: pd.DataFrame, by: str) -> pd.DataFrame:
    """Verdict rates and average interest for each group of customers."""
    columns = [by.title(), "Customers", "Accept %", "Conditional %", "Reject %", "Avg interest", "Top concern"]
    ok = _ok(frame).dropna(subset=[by])
    if ok.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for group, part in ok.groupby(by):
        n = len(part)
        concern = part["main_concern"].dropna().mode()
        rows.append(
            {
                columns[0]: group,
                "Customers": n,
                "Accept %": _rate(part, n, "ACCEPT"),
                "Conditional %": _rate(part, n, "CONDITIONAL"),
                "Reject %": _rate(part, n, "REJECT"),
                "Avg interest": round(float(part["purchase_interest"].mean()), 1),
                "Top concern": concern.iloc[0] if len(concern) else "-",
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values("Accept %", ascending=False).reset_index(drop=True)


def price_experiment_table(pairs: list[tuple[Simulation, pd.DataFrame]]) -> pd.DataFrame:
    """One row per price point, built from the same population.

    'Revenue index' is price x acceptance rate: a heuristic for comparing
    price points, not a revenue forecast.
    """
    columns = ["Price", "Evaluated", "Accept %", "Conditional %", "Reject %", "Avg interest", "Failed", "Revenue index"]
    rows = []
    for sim, frame in pairs:
        summary = summarize(sim, frame)
        rows.append(
            {
                "Price": sim.product_price,
                "Evaluated": summary["evaluated"],
                "Accept %": summary["accept_rate"],
                "Conditional %": summary["conditional_rate"],
                "Reject %": summary["reject_rate"],
                "Avg interest": summary["avg_interest"],
                "Failed": summary["failed"],
                "Revenue index": round(sim.product_price * summary["accept_rate"] / 100, 2),
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values("Price").reset_index(drop=True)


def best_price(table: pd.DataFrame) -> Optional[float]:
    if table.empty or table["Evaluated"].sum() == 0:
        return None
    return float(table.loc[table["Revenue index"].idxmax(), "Price"])


def history_frame(simulations: Iterable[Simulation], summaries: dict[str, dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for sim in simulations:
        s = summaries.get(sim.id, {})
        rows.append(
            {
                "Created": sim.created_at,
                "Name": sim.name,
                "Product": sim.product_name,
                "Price": sim.product_price,
                "Provider": sim.provider,
                "Status": sim.status.value,
                "Customers": sim.total,
                "Succeeded": sim.succeeded,
                "Failed": sim.failed,
                "Accept %": s.get("accept_rate"),
                "Experiment": sim.experiment_id or "",
                "Simulation ID": sim.id,
            }
        )
    return pd.DataFrame(rows)


def export_frame(frame: pd.DataFrame, path: str | Path) -> Path:
    """Write a table to CSV (UTF-8 with BOM so spreadsheet apps read it correctly)."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(target, index=False, encoding="utf-8-sig")
    return target


from __future__ import annotations

import pandas as pd

from analysis.dataframe import add_price_sensitivity_band, successful

DECISIONS = ["ACCEPT", "CONDITIONAL", "REJECT"]


def summary(df: pd.DataFrame) -> dict:
    ok = successful(df)
    evaluated = len(ok)
    failed = int((df["status"] == "failed").sum()) if not df.empty else 0
    counts = {d: int((ok["decision"] == d).sum()) for d in DECISIONS}

    def pct(n: int) -> float | None:
        return round(100 * n / evaluated, 1) if evaluated else None

    return {
        "requested": len(df),
        "evaluated": evaluated,
        "failed": failed,
        "counts": counts,
        "acceptance_rate": pct(counts["ACCEPT"]),
        "rejection_rate": pct(counts["REJECT"]),
        "conditional_rate": pct(counts["CONDITIONAL"]),
        "average_purchase_interest": round(float(ok["purchase_interest"].mean()), 1) if evaluated else None,
    }


def rejection_concerns(df: pd.DataFrame, top: int = 5) -> list[tuple[str, int]]:
    ok = successful(df)
    rejected = ok[ok["decision"] == "REJECT"]
    if rejected.empty:
        return []
    counts = (
        rejected["main_concern"].fillna("unspecified").str.strip().str.lower()
        .value_counts().head(top)
    )
    return [(text, int(n)) for text, n in counts.items()]


def common_suggestions(df: pd.DataFrame, top: int = 3) -> list[tuple[str, int]]:
    """Most frequent suggestions from customers who did not accept outright."""
    ok = successful(df)
    not_accepted = ok[ok["decision"] != "ACCEPT"]
    suggestions = not_accepted["suggestion"].dropna().str.strip()
    suggestions = suggestions[suggestions != ""]
    if suggestions.empty:
        return []
    return [(text, int(n)) for text, n in suggestions.value_counts().head(top).items()]


def segment_acceptance(df: pd.DataFrame, by: str) -> pd.DataFrame:
    """Compare decisions across a segment column such as occupation or income_level."""
    frame = add_price_sensitivity_band(successful(df))
    columns = [by, "evaluated", "accept_rate", "reject_rate", "average_interest"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    tmp = frame.assign(
        _accept=(frame["decision"] == "ACCEPT").astype(float),
        _reject=(frame["decision"] == "REJECT").astype(float),
    )
    grouped = (
        tmp.groupby(by, dropna=False)
        .agg(evaluated=("customer_id", "count"), accept_rate=("_accept", "mean"),
             reject_rate=("_reject", "mean"), average_interest=("purchase_interest", "mean"))
        .reset_index()
    )
    grouped["accept_rate"] = (grouped["accept_rate"] * 100).round(1)
    grouped["reject_rate"] = (grouped["reject_rate"] * 100).round(1)
    grouped["average_interest"] = grouped["average_interest"].round(1)
    return grouped.sort_values("evaluated", ascending=False).reset_index(drop=True)


def compare_experiments(experiments: dict[str, tuple[float, pd.DataFrame]]) -> pd.DataFrame:
    """`experiments` maps a name to (price, evaluation DataFrame), ordered by price."""
    rows = []
    for name, (price, df) in experiments.items():
        s = summary(df)
        rows.append({
            "experiment": name,
            "price": price,
            "evaluated": s["evaluated"],
            "accept_rate": s["acceptance_rate"],
            "conditional_rate": s["conditional_rate"],
            "reject_rate": s["rejection_rate"],
            "average_interest": s["average_purchase_interest"],
        })
    return pd.DataFrame(rows)

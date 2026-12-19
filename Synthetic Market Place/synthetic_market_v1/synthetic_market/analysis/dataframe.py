from __future__ import annotations

import numpy as np
import pandas as pd

EVALUATION_COLUMNS = [
    "id", "simulation_id", "customer_id", "status", "occupation", "income_level",
    "price_sensitivity", "quality_priority", "decision", "purchase_interest",
    "reason", "main_concern", "suggestion", "feedback", "error",
]


def to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Works for an empty list too, because the columns are always set explicitly."""
    return pd.DataFrame(rows, columns=EVALUATION_COLUMNS)


def successful(df: pd.DataFrame) -> pd.DataFrame:
    """Only rows that produced a real evaluation. Failed rows never count as rejections."""
    if df.empty:
        return df
    return df[df["status"] == "ok"]


def add_price_sensitivity_band(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    sensitivity = pd.to_numeric(out["price_sensitivity"], errors="coerce")
    conditions = [sensitivity < 1 / 3, sensitivity < 2 / 3, sensitivity >= 2 / 3]
    out["price_sensitivity_band"] = np.select(conditions, ["low", "medium", "high"], default="unknown")
    return out

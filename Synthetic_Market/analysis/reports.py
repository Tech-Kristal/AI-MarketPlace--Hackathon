from __future__ import annotations

from pathlib import Path

import pandas as pd

from analysis.metrics import common_suggestions, rejection_concerns, summary
from models.product import Product

LIMITATIONS = [
    "These are synthetic AI-generated evaluations, NOT results from real consumer surveys or purchases.",
    "Customer populations are generated profiles; their demographics do not represent a real market.",
    "Price experiments compare simulated responses and do not prove real-world price elasticity.",
    "Model answers can vary between runs. Treat results as a research starting point, not a forecast.",
]


def export_csv(df: pd.DataFrame, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def _md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No data._"
    header = "| " + " | ".join(str(c) for c in df.columns) + " |"
    divider = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, divider, *body])


def build_report(
    *,
    product: Product,
    simulation: dict,
    df: pd.DataFrame,
    segments: dict[str, pd.DataFrame],
    mode: str,
) -> str:
    s = summary(df)
    provider_label = (
        "MOCK (rule-based, NOT Gemini)" if mode == "mock" else f"Gemini ({mode})"
    )
    concerns = rejection_concerns(df)
    suggestions = common_suggestions(df)

    lines = [
        f"# Synthetic Market Report: {product.name}",
        "",
        "> These are **synthetic AI-generated evaluations**, not actual consumer survey results.",
        "",
        "## 1. Product",
        f"- ID: {product.product_id}",
        f"- Category: {product.category}",
        f"- Tested price: {simulation['price']} {product.currency}",
        "",
        "## 2. Simulation configuration",
        f"- Simulation ID: {simulation['id']}",
        f"- Experiment ID: {simulation['experiment_id'] or 'none'}",
        f"- Evaluation source: {provider_label}",
        f"- Status: {simulation['status']}",
        f"- Customer population size: {simulation['population_size']}",
        "",
        "## 3. Observed results (computed from stored evaluations)",
        f"- Successful evaluations: {s['evaluated']}",
        f"- Failed evaluations (not counted as rejections): {s['failed']}",
        f"- Acceptance rate: {_fmt(s['acceptance_rate'])}%",
        f"- Rejection rate: {_fmt(s['rejection_rate'])}%",
        f"- Conditional rate: {_fmt(s['conditional_rate'])}%",
        f"- Average purchase interest: {_fmt(s['average_purchase_interest'])} / 100",
        "",
        "### Frequent rejection concerns",
    ]
    lines += [f"- {text} ({n})" for text, n in concerns] or ["- None recorded."]
    lines += ["", "## 4. Customer segment analysis"]
    for name, table in segments.items():
        lines += [f"### By {name.replace('_', ' ')}", _md_table(table), ""]
    lines += ["## 5. AI-generated improvement suggestions",
              "_These come from the model's answers and have not been validated against real customers._"]
    lines += [f"- {text} (mentioned {n} times)" for text, n in suggestions] or ["- None recorded."]
    lines += ["", "## 6. Simulation limitations"]
    lines += [f"- {item}" for item in LIMITATIONS]
    return "\n".join(lines) + "\n"


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value}"

import pandas as pd

from analysis.dataframe import EVALUATION_COLUMNS, to_dataframe
from analysis.metrics import compare_experiments, rejection_concerns, segment_acceptance, summary


def row(cid, status="ok", decision="ACCEPT", interest=70, concern="price", occupation="Student", income="low"):
    base = {col: None for col in EVALUATION_COLUMNS}
    base.update({
        "customer_id": cid, "status": status, "decision": decision if status == "ok" else None,
        "purchase_interest": interest if status == "ok" else None,
        "main_concern": concern if status == "ok" else None,
        "suggestion": "s" if status == "ok" else None,
        "occupation": occupation, "income_level": income,
        "price_sensitivity": 0.9, "quality_priority": 0.5,
    })
    return base


def test_empty_dataframe_is_safe():
    df = to_dataframe([])
    s = summary(df)
    assert s["evaluated"] == 0
    assert s["acceptance_rate"] is None
    assert rejection_concerns(df) == []
    assert segment_acceptance(df, "occupation").empty


def test_failed_rows_are_not_counted_as_rejections():
    df = to_dataframe([
        row("C1", decision="ACCEPT"),
        row("C2", decision="REJECT"),
        row("C3", status="failed"),
        row("C4", status="failed"),
    ])
    s = summary(df)
    assert s["evaluated"] == 2
    assert s["failed"] == 2
    assert s["rejection_rate"] == 50.0  # 1 of 2 evaluated, not 1 of 4 requested
    assert s["acceptance_rate"] == 50.0


def test_rates_sum_to_hundred_for_evaluated_customers():
    df = to_dataframe([row("C1", decision="ACCEPT"), row("C2", decision="CONDITIONAL"),
                       row("C3", decision="REJECT"), row("C4", decision="REJECT")])
    s = summary(df)
    assert round(s["acceptance_rate"] + s["conditional_rate"] + s["rejection_rate"], 1) == 100.0


def test_average_interest():
    df = to_dataframe([row("C1", interest=60), row("C2", interest=80)])
    assert summary(df)["average_purchase_interest"] == 70.0


def test_rejection_concerns_ranked():
    df = to_dataframe([
        row("C1", decision="REJECT", concern="High price"),
        row("C2", decision="REJECT", concern="high price"),
        row("C3", decision="REJECT", concern="Poor quality"),
        row("C4", decision="ACCEPT", concern="Nothing"),
    ])
    top = rejection_concerns(df)
    assert top[0] == ("high price", 2)


def test_segment_acceptance_by_occupation():
    df = to_dataframe([
        row("C1", decision="ACCEPT", occupation="Nurse", income="middle"),
        row("C2", decision="REJECT", occupation="Nurse", income="middle"),
        row("C3", decision="ACCEPT", occupation="Student", income="low"),
    ])
    table = segment_acceptance(df, "occupation").set_index("occupation")
    assert table.loc["Nurse", "accept_rate"] == 50.0
    assert table.loc["Student", "accept_rate"] == 100.0


def test_compare_experiments_lists_each_price():
    cheap = to_dataframe([row("C1", decision="ACCEPT"), row("C2", decision="ACCEPT")])
    dear = to_dataframe([row("C1", decision="REJECT"), row("C2", decision="ACCEPT")])
    table = compare_experiments({"60 USD": (60, cheap), "80 USD": (80, dear)})
    assert list(table["experiment"]) == ["60 USD", "80 USD"]
    assert table.set_index("experiment").loc["60 USD", "accept_rate"] == 100.0
    assert table.set_index("experiment").loc["80 USD", "accept_rate"] == 50.0

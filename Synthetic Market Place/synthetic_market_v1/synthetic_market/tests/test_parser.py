import json

from ai.response_parser import parse_batch_response


def ev(cid, decision="ACCEPT", interest=70):
    return {"customer_id": cid, "decision": decision, "purchase_interest": interest,
            "reason": "r", "main_concern": "m", "suggestion": "s", "feedback": "f"}


def test_parses_valid_array():
    results, problems = parse_batch_response(json.dumps([ev("C001"), ev("C002")]), ["C001", "C002"])
    assert set(results) == {"C001", "C002"}
    assert problems == []


def test_strips_markdown_fences():
    raw = "```json\n" + json.dumps([ev("C001")]) + "\n```"
    results, _ = parse_batch_response(raw, ["C001"])
    assert "C001" in results


def test_accepts_wrapper_object():
    raw = json.dumps({"evaluations": [ev("C001")]})
    results, _ = parse_batch_response(raw, ["C001"])
    assert "C001" in results


def test_invalid_json_returns_problem_not_exception():
    results, problems = parse_batch_response("not json", ["C001"])
    assert results == {}
    assert problems and "invalid JSON" in problems[0]


def test_unknown_decision_is_rejected():
    results, problems = parse_batch_response(json.dumps([ev("C001", decision="MAYBE")]), ["C001"])
    assert results == {}
    assert problems


def test_unexpected_customer_is_reported():
    results, problems = parse_batch_response(json.dumps([ev("C999")]), ["C001"])
    assert results == {}
    assert any("unexpected" in p for p in problems)


def test_duplicate_customer_keeps_first_only():
    raw = json.dumps([ev("C001", interest=10), ev("C001", interest=90)])
    results, problems = parse_batch_response(raw, ["C001"])
    assert results["C001"].purchase_interest == 10
    assert any("duplicate" in p for p in problems)


def test_out_of_range_interest_rejected():
    results, problems = parse_batch_response(json.dumps([ev("C001", interest=150)]), ["C001"])
    assert results == {}
    assert problems

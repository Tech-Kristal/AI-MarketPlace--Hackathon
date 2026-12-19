from __future__ import annotations

import json
import re

from pydantic import ValidationError

from models.evaluation import EvaluationResult

_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_batch_response(
    raw_text: str, expected_ids: list[str]
) -> tuple[dict[str, EvaluationResult], list[str]]:
    problems: list[str] = []
    cleaned = _CODE_FENCE.sub("", raw_text.strip()).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return {}, [f"invalid JSON: {exc}"]

    if isinstance(data, dict) and "evaluations" in data:
        data = data["evaluations"]
    if not isinstance(data, list):
        return {}, ["expected a JSON array of evaluations"]

    expected = set(expected_ids)
    results: dict[str, EvaluationResult] = {}
    for item in data:
        try:
            evaluation = EvaluationResult.model_validate(item)
        except ValidationError as exc:
            problems.append(f"invalid evaluation: {exc.errors()[0]['msg']}")
            continue
        if evaluation.customer_id not in expected:
            problems.append(f"unexpected customer_id {evaluation.customer_id}")
        elif evaluation.customer_id in results:
            problems.append(f"duplicate customer_id {evaluation.customer_id}")
        else:
            results[evaluation.customer_id] = evaluation
    return results, problems

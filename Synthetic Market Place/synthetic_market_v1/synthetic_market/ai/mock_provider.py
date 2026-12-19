from __future__ import annotations

import json

from ai.provider import AIProvider
from models.customer import Customer
from models.evaluation import Decision, EvaluationResult
from models.product import Product


class MockProvider(AIProvider):
    name = "mock"

    def evaluate_batch(self, product: Product, customers: list[Customer]) -> str:
        results = [self._evaluate_one(product, c).model_dump(mode="json") for c in customers]
        return json.dumps(results)

    @staticmethod
    def _evaluate_one(product: Product, customer: Customer) -> EvaluationResult:
        over = product.price / customer.budget  # 1.0 means the price equals the budget
        p = customer.personality

        score = 70 + 15 * p.innovation_interest + 10 * p.quality_priority
        score -= 30 * p.price_sensitivity * min(max(over, 0.0), 2.0)
        if over > 1:
            score -= 25 * (over - 1)
        score = int(round(min(max(score, 0.0), 100.0)))

        if over > 1 and score < 50:
            decision = Decision.REJECT
        elif over <= 1 and score >= 60:
            decision = Decision.ACCEPT
        else:
            decision = Decision.CONDITIONAL

        if over > 1:
            concern, suggestion = "Price is above the customer's budget", "Lower the price or offer a smaller option"
        elif p.quality_priority > 0.7:
            concern, suggestion = "Quality is not clearly demonstrated", "Publish reviews or durability tests"
        elif p.innovation_interest < 0.4:
            concern, suggestion = "Little perceived novelty", "Highlight one distinctive feature"
        else:
            concern, suggestion = "Value versus alternatives is unclear", "Compare price and features with competitors"

        return EvaluationResult(
            customer_id=customer.id,
            decision=decision,
            purchase_interest=score,
            reason=f"[MOCK] Rule-based estimate: price is {over:.2f}x the customer's budget.",
            main_concern=concern,
            suggestion=suggestion,
            feedback="[MOCK] " + ("Too expensive for my budget." if over > 1 else "Reasonable for what it offers."),
        )

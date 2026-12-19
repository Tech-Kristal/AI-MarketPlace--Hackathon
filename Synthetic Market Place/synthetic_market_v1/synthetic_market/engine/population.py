from __future__ import annotations

import random

from models.customer import Customer, Personality, Preferences

MAX_POPULATION = 500

# (occupation, income_level, (min_budget, max_budget))
OCCUPATIONS: list[tuple[str, str, tuple[int, int]]] = [
    ("Student", "low", (20, 120)),
    ("Retail worker", "low", (40, 200)),
    ("Warehouse worker", "low", (30, 180)),
    ("Nurse", "middle", (150, 600)),
    ("Teacher", "middle", (150, 500)),
    ("Accountant", "middle", (200, 700)),
    ("Freelance designer", "middle", (100, 700)),
    ("Retired", "middle", (80, 400)),
    ("Software engineer", "high", (400, 2000)),
    ("Small business owner", "high", (300, 1500)),
]
FIRST_NAMES = ["Alex", "Maria", "Sam", "Priya", "Liam", "Sofia", "Omar", "Yuki", "Chen", "Noah",
               "Amara", "Diego", "Elena", "Kofi", "Hana", "Lucas", "Nadia", "Ravi", "Ines", "Tomas"]
LAST_NAMES = ["Silva", "Khan", "Novak", "Tanaka", "Okafor", "Moreau", "Haddad", "Rossi", "Berg", "Patel"]
INTERESTS = ["technology", "music", "fitness", "gaming", "travel", "cooking",
             "fashion", "photography", "outdoors", "reading"]
BRANDS = ["Sony", "Apple", "Samsung", "Bose", "Anker", "Logitech", "Generic"]
FREQUENCIES = ["rare", "occasional", "frequent"]
DECISION_STYLES = ["quality_seeker", "brand_driven", "impulsive", "research_driven"]


def generate_population(count: int, seed: int = 42) -> list[Customer]:
    """Create `count` unique customers reproducibly from `seed`.

    Uniqueness is enforced on the personality vector, so no two customers share
    identical personality values.
    """
    if not 1 <= count <= MAX_POPULATION:
        raise ValueError(f"count must be between 1 and {MAX_POPULATION}, got {count}")

    rng = random.Random(seed)
    customers: list[Customer] = []
    seen_signatures: set[tuple[float, ...]] = set()
    attempts = 0
    max_attempts = count * 100

    while len(customers) < count:
        attempts += 1
        if attempts > max_attempts:
            raise RuntimeError("Could not generate enough unique personality profiles")

        personality = Personality(
            price_sensitivity=round(rng.random(), 2),
            quality_priority=round(rng.random(), 2),
            brand_loyalty=round(rng.random(), 2),
            innovation_interest=round(rng.random(), 2),
        )
        signature = tuple(personality.model_dump().values())
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)

        occupation, income_level, (low, high) = rng.choice(OCCUPATIONS)
        # Realistic link: highly price-sensitive people tend to be budget-conscious.
        if personality.price_sensitivity > 0.7:
            decision_style = "budget_conscious"
        else:
            decision_style = rng.choice(DECISION_STYLES)

        customers.append(
            Customer(
                id=f"C{len(customers) + 1:03d}",
                name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                occupation=occupation,
                income_level=income_level,
                budget=float(rng.randint(low, high)),
                personality=personality,
                preferences=Preferences(
                    interests=rng.sample(INTERESTS, k=rng.randint(1, 3)),
                    preferred_brands=rng.sample(BRANDS, k=rng.randint(0, 2)),
                    purchase_frequency=rng.choice(FREQUENCIES),
                ),
                decision_style=decision_style,
            )
        )
    return customers

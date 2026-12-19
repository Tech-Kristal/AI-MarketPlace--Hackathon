from __future__ import annotations

import random

from .models import Customer, IncomeLevel, Population, new_id

FIRST_NAMES = [
    "Amara", "Liam", "Sofia", "Kenji", "Priya", "Mateo", "Fatima", "Noah", "Ingrid",
    "Diego", "Aisha", "Lucas", "Mei", "Omar", "Chloe", "Ravi", "Elena", "Yusuf",
    "Hannah", "Tomas", "Zara", "Kwame", "Lena", "Hiro", "Nadia", "Sam", "Ines", "Ahmed",
]
LAST_NAMES = [
    "Okafor", "Chen", "Rossi", "Patel", "Nguyen", "Müller", "Silva", "Kim", "Haddad",
    "Johansson", "Garcia", "Mensah", "Tanaka", "Dubois", "Ortiz", "Novak", "Reyes", "Byrne",
]
OCCUPATIONS = [
    "Teacher", "Software engineer", "Nurse", "Small business owner", "Student",
    "Retail assistant", "Accountant", "Electrician", "Graphic designer", "Civil servant",
    "Farmer", "Freelance writer", "Warehouse worker", "Doctor", "Chef", "Truck driver",
    "Retired engineer", "Marketing manager", "Librarian", "Mechanic",
]
PERSONALITIES = [
    "Practical and frugal", "Enthusiastic early adopter", "Cautious and research-driven",
    "Busy and convenience-focused", "Status-conscious", "Loyal to trusted brands",
    "Environmentally minded", "Impulsive but budget-aware", "Skeptical of marketing claims",
    "Family-oriented planner",
]
PREFERENCES = [
    "durability", "eco-friendly materials", "brand reputation", "low maintenance",
    "fast delivery", "local production", "warranty", "design", "energy efficiency",
    "customer support", "compact size", "premium finish", "value bundles", "easy returns",
]

# income -> (probability, budget range, price-sensitivity centre, quality-priority centre)
INCOME_PROFILE = {
    IncomeLevel.LOW: (0.35, (20.0, 150.0), 0.75, 0.40),
    IncomeLevel.MIDDLE: (0.45, (80.0, 500.0), 0.50, 0.55),
    IncomeLevel.HIGH: (0.20, (250.0, 2000.0), 0.25, 0.75),
}


def _clamp01(value: float) -> float:
    return round(min(1.0, max(0.0, value)), 3)


def _sample_income(rng: random.Random) -> IncomeLevel:
    roll = rng.random()
    cumulative = 0.0
    for level, (weight, _, _, _) in INCOME_PROFILE.items():
        cumulative += weight
        if roll <= cumulative:
            return level
    return IncomeLevel.MIDDLE


def generate_customers(population: Population) -> list[Customer]:
    """Create the customers for a population, deterministically from its seed."""
    rng = random.Random(population.seed)
    customers: list[Customer] = []
    for position in range(population.size):
        income = _sample_income(rng)
        _, (low, high), sens_centre, quality_centre = INCOME_PROFILE[income]
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        customers.append(
            Customer(
                id=new_id(),
                population_id=population.id,
                position=position,
                name=f"{first} {last}",
                age=int(round(rng.triangular(18, 80, 38))),
                occupation=rng.choice(OCCUPATIONS),
                income_level=income,
                budget=round(rng.uniform(low, high), 2),
                price_sensitivity=_clamp01(sens_centre + rng.uniform(-0.2, 0.2)),
                quality_priority=_clamp01(quality_centre + rng.uniform(-0.2, 0.2)),
                personality=rng.choice(PERSONALITIES),
                preferences=rng.sample(PREFERENCES, k=rng.randint(1, 4)),
            )
        )
    return customers


def create_population(name: str, size: int, seed: int) -> tuple[Population, list[Customer]]:
    """Validate parameters and generate a population with its customers."""
    population = Population(name=name, size=size, seed=seed)
    return population, generate_customers(population)

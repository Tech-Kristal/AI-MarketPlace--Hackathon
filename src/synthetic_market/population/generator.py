import random
from synthetic_market.models import Customer
import json
from pathlib import Path
from synthetic_market.models import Customer


def generate_population(count: int, seed: int = 42):    # using random cuz i cant make hundreds by my own so
    random.seed(seed)

    occupations = [
        "berojgar"
        "student",
        "teacher",
        "engineer",
        "business_owner",
        "employee",
        "freelancer"
    ]

    income_levels = ["low", "middle", "high"]

    personalities = [
        "practical",
        "ambitious",
        "careful",
        "curious",
        "price_conscious"
    ]

    preferences = [
        "affordable",
        "durable",
        "high_quality",
        "modern_design",
        "easy_to_use",
        "reliable"
    ]

    customers = []

    for i in range(1, count + 1):

        occupation = random.choice(occupations)
        income = random.choice(income_levels)

        if income == "low":
            budget = random.randint(100, 500)
        elif income == "middle":
            budget = random.randint(500, 1500)
        else:
            budget = random.randint(1500, 5000)

        customer = Customer(
            customer_id=f"CUST_{i:04d}",
            age=random.randint(18, 65),
            occupation=occupation,
            income_level=income,
            budget=budget,
            price_sensitivity=round(random.uniform(0, 1), 2),
            quality_priority=round(random.uniform(0, 1), 2),
            personality=random.choice(personalities),
            preferences=random.sample(preferences, 3)
        )

        customers.append(customer)

    return customers
#for testiong , make test_population.py in root folder and create an example to run it >

def save_population(customers, file_path):
    file_path = Path(file_path)

    file_path.parent.mkdir(parents=True, exist_ok=True)

    data = [customer.model_dump() for customer in customers]

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

    print(f"Saved {len(customers)} customers to {file_path}")


def load_population(file_path):
    file_path = Path(file_path)

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    customers = [Customer(**item) for item in data]

    print(f"Loaded {len(customers)} customers from {file_path}")

    return customers

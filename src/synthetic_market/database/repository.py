import json

from synthetic_market.database.connection import get_connection
from synthetic_market.models import Customer


def save_customers(customers):
    connection = get_connection()
    cursor = connection.cursor()

    for customer in customers:
        cursor.execute("""
            INSERT OR REPLACE INTO customers (
                customer_id,
                age,
                occupation,
                income_level,
                budget,
                price_sensitivity,
                quality_priority,
                personality,
                preferences
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            customer.customer_id,
            customer.age,
            customer.occupation,
            customer.income_level,
            customer.budget,
            customer.price_sensitivity,
            customer.quality_priority,
            customer.personality,
            json.dumps(customer.preferences)
        ))

    connection.commit()
    connection.close()

    print(f"Saved {len(customers)} customers to SQLite.")


def load_customers():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM customers")

    rows = cursor.fetchall()
    connection.close()

    customers = []

    for row in rows:
        customer = Customer(
            customer_id=row[0],
            age=row[1],
            occupation=row[2],
            income_level=row[3],
            budget=row[4],
            price_sensitivity=row[5],
            quality_priority=row[6],
            personality=row[7],
            preferences=json.loads(row[8])
        )

        customers.append(customer)

    print(f"Loaded {len(customers)} customers from SQLite.")

    return customers

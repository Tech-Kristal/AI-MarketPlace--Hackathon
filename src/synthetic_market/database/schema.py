from synthetic_market.database.connection import get_connection


def create_tables():
    connection = get_connection()

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            age INTEGER,
            occupation TEXT,
            income_level TEXT,
            budget REAL,
            price_sensitivity REAL,
            quality_priority REAL,
            personality TEXT,
            preferences TEXT
        )
    """)

    connection.commit()
    connection.close()

    print("Database tables are ready.")

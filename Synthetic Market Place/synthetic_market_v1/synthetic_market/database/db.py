from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    product_id  TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,
    price       REAL NOT NULL CHECK (price > 0),
    currency    TEXT NOT NULL,
    data_json   TEXT NOT NULL,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS product_images (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  TEXT NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    file_path   TEXT NOT NULL,
    source_url  TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS experiments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  TEXT NOT NULL REFERENCES products(product_id),
    name        TEXT NOT NULL,
    price       REAL NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (product_id, name)
);

CREATE TABLE IF NOT EXISTS simulations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id      TEXT NOT NULL REFERENCES products(product_id),
    experiment_id   INTEGER REFERENCES experiments(id),
    provider        TEXT NOT NULL,
    price           REAL NOT NULL,
    population_size INTEGER NOT NULL,
    status          TEXT NOT NULL DEFAULT 'running',
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS evaluations (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id     INTEGER NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    customer_id       TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('ok', 'failed')),
    occupation        TEXT,
    income_level      TEXT,
    price_sensitivity REAL,
    quality_priority  REAL,
    decision          TEXT CHECK (decision IN ('ACCEPT', 'REJECT', 'CONDITIONAL')),
    purchase_interest INTEGER,
    reason            TEXT,
    main_concern      TEXT,
    suggestion        TEXT,
    feedback          TEXT,
    error             TEXT,
    UNIQUE (simulation_id, customer_id)
);

CREATE INDEX IF NOT EXISTS idx_evaluations_simulation ON evaluations(simulation_id);
CREATE INDEX IF NOT EXISTS idx_simulations_product ON simulations(product_id);
CREATE INDEX IF NOT EXISTS idx_product_images_product ON product_images(product_id);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def migrate(conn: sqlite3.Connection) -> None:
    """Apply safe, idempotent migrations to existing databases."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    applied = {
        row[0] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
    }

    if 1 not in applied:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS product_images (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id  TEXT NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
                file_path   TEXT NOT NULL,
                source_url  TEXT NOT NULL DEFAULT '',
                created_at  TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_product_images_product ON product_images(product_id)"
        )
        conn.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (1)")
        conn.commit()


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open the database, enable foreign keys, create tables, and apply migrations."""
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    migrate(conn)
    return conn

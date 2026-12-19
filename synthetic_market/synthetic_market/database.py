from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional, TypeVar

from pydantic import BaseModel

from .models import (
    Customer,
    Evaluation,
    EvaluationStatus,
    Experiment,
    Population,
    Product,
    Simulation,
    Verdict,
)

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS populations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    seed INTEGER NOT NULL,
    size INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    population_id TEXT NOT NULL REFERENCES populations(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    age INTEGER NOT NULL,
    occupation TEXT NOT NULL,
    income_level TEXT NOT NULL,
    budget REAL NOT NULL,
    price_sensitivity REAL NOT NULL,
    quality_priority REAL NOT NULL,
    personality TEXT NOT NULL,
    preferences TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_customers_population ON customers(population_id, position);
CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price REAL NOT NULL,
    quality INTEGER NOT NULL,
    features TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS experiments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT NOT NULL,
    population_id TEXT NOT NULL REFERENCES populations(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    prices TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS simulations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT NOT NULL,
    product_price REAL NOT NULL,
    product_snapshot TEXT NOT NULL DEFAULT '{}',
    population_id TEXT NOT NULL REFERENCES populations(id) ON DELETE CASCADE,
    experiment_id TEXT REFERENCES experiments(id) ON DELETE SET NULL,
    provider TEXT NOT NULL,
    status TEXT NOT NULL,
    total INTEGER NOT NULL DEFAULT 0,
    succeeded INTEGER NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_simulations_created ON simulations(created_at);
CREATE TABLE IF NOT EXISTS evaluations (
    simulation_id TEXT NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL,
    verdict TEXT,
    purchase_interest INTEGER,
    reason TEXT NOT NULL DEFAULT '',
    main_concern TEXT NOT NULL DEFAULT '',
    suggestion TEXT NOT NULL DEFAULT '',
    feedback TEXT NOT NULL DEFAULT '',
    error TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (simulation_id, customer_id)
);
"""

T = TypeVar("T", bound=BaseModel)


def _dump_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _load(model: type[T], row: sqlite3.Row, json_fields: Optional[dict[str, Any]] = None) -> T:
    """Build a model from a row. json_fields maps column name -> default used when empty."""
    data = dict(row)
    for name, default in (json_fields or {}).items():
        data[name] = json.loads(data[name] or json.dumps(default))
    return model(**data)


class Database:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self._path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self._path, check_same_thread=False, timeout=30, isolation_level=None
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA busy_timeout = 5000")
        if self._path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
        with self._lock:
            self._conn.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        """Upgrade databases created by older versions. Adds columns only; never drops data."""
        columns = {row["name"] for row in self._all("PRAGMA table_info(simulations)")}
        with self._write() as cur:
            if "message" not in columns:
                cur.execute("ALTER TABLE simulations ADD COLUMN message TEXT NOT NULL DEFAULT ''")
            cur.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @property
    def path(self) -> str:
        return self._path

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ----- low-level helpers -------------------------------------------------
    @contextmanager
    def _write(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn.cursor()
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            else:
                self._conn.execute("COMMIT")

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def _one(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def _scalar(self, sql: str, params: tuple = ()) -> Any:
        row = self._one(sql, params)
        return row[0] if row else None

    # ----- populations and customers ----------------------------------------
    def save_population(self, population: Population, customers: list[Customer]) -> None:
        with self._write() as cur:
            cur.execute(
                "INSERT INTO populations (id, name, seed, size, created_at) VALUES (?,?,?,?,?)",
                (population.id, population.name, population.seed, population.size, population.created_at),
            )
            cur.executemany(
                """INSERT INTO customers (id, population_id, position, name, age, occupation,
                   income_level, budget, price_sensitivity, quality_priority, personality, preferences)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    (
                        c.id, population.id, c.position, c.name, c.age, c.occupation,
                        c.income_level.value, c.budget, c.price_sensitivity, c.quality_priority,
                        c.personality, _dump_json(c.preferences),
                    )
                    for c in customers
                ],
            )

    def list_populations(self) -> list[Population]:
        return [_load(Population, r) for r in self._all("SELECT * FROM populations ORDER BY created_at DESC")]

    def get_population(self, population_id: str) -> Optional[Population]:
        row = self._one("SELECT * FROM populations WHERE id = ?", (population_id,))
        return _load(Population, row) if row else None

    def get_customers(self, population_id: str) -> list[Customer]:
        rows = self._all(
            "SELECT * FROM customers WHERE population_id = ? ORDER BY position", (population_id,)
        )
        return [_load(Customer, r, {"preferences": []}) for r in rows]

    # ----- products -----------------------------------------------------------
    def save_product(self, product: Product) -> None:
        with self._write() as cur:
            cur.execute(
                """INSERT INTO products (id, name, category, description, price, quality, features,
                   created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET name=excluded.name, category=excluded.category,
                   description=excluded.description, price=excluded.price, quality=excluded.quality,
                   features=excluded.features, updated_at=excluded.updated_at""",
                (
                    product.id, product.name, product.category, product.description, product.price,
                    product.quality, _dump_json(product.features), product.created_at, product.updated_at,
                ),
            )

    def list_products(self) -> list[Product]:
        rows = self._all("SELECT * FROM products ORDER BY name COLLATE NOCASE")
        return [_load(Product, r, {"features": []}) for r in rows]

    def get_product(self, product_id: str) -> Optional[Product]:
        row = self._one("SELECT * FROM products WHERE id = ?", (product_id,))
        return _load(Product, row, {"features": []}) if row else None

    def delete_product(self, product_id: str) -> None:
        with self._write() as cur:
            cur.execute("DELETE FROM products WHERE id = ?", (product_id,))

    # ----- experiments --------------------------------------------------------
    def save_experiment(self, exp: Experiment) -> None:
        with self._write() as cur:
            cur.execute(
                """INSERT INTO experiments (id, name, product_id, product_name, population_id,
                   provider, prices, created_at) VALUES (?,?,?,?,?,?,?,?)""",
                (exp.id, exp.name, exp.product_id, exp.product_name, exp.population_id,
                 exp.provider, _dump_json(exp.prices), exp.created_at),
            )

    def list_experiments(self) -> list[Experiment]:
        rows = self._all("SELECT * FROM experiments ORDER BY created_at DESC")
        return [_load(Experiment, r, {"prices": []}) for r in rows]

    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        row = self._one("SELECT * FROM experiments WHERE id = ?", (experiment_id,))
        return _load(Experiment, row, {"prices": []}) if row else None

    # ----- simulations --------------------------------------------------------
    def create_simulation(self, sim: Simulation) -> None:
        with self._write() as cur:
            cur.execute(
                """INSERT INTO simulations (id, name, product_id, product_name, product_price,
                   product_snapshot, population_id, experiment_id, provider, status, total,
                   succeeded, failed, message, created_at, completed_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    sim.id, sim.name, sim.product_id, sim.product_name, sim.product_price,
                    _dump_json(sim.product_snapshot), sim.population_id, sim.experiment_id,
                    sim.provider, sim.status.value, sim.total, sim.succeeded, sim.failed,
                    sim.message, sim.created_at, sim.completed_at,
                ),
            )

    def update_simulation(self, sim: Simulation) -> None:
        with self._write() as cur:
            cur.execute(
                """UPDATE simulations SET status=?, total=?, succeeded=?, failed=?, message=?,
                   completed_at=? WHERE id=?""",
                (sim.status.value, sim.total, sim.succeeded, sim.failed, sim.message,
                 sim.completed_at, sim.id),
            )

    def get_simulation(self, simulation_id: str) -> Optional[Simulation]:
        row = self._one("SELECT * FROM simulations WHERE id = ?", (simulation_id,))
        return _load(Simulation, row, {"product_snapshot": {}}) if row else None

    def list_simulations(self, limit: Optional[int] = None) -> list[Simulation]:
        sql = "SELECT * FROM simulations ORDER BY created_at DESC"
        params: tuple = ()
        if limit:
            sql += " LIMIT ?"
            params = (int(limit),)
        return [_load(Simulation, r, {"product_snapshot": {}}) for r in self._all(sql, params)]

    def list_experiment_simulations(self, experiment_id: str) -> list[Simulation]:
        rows = self._all(
            "SELECT * FROM simulations WHERE experiment_id = ? ORDER BY product_price",
            (experiment_id,),
        )
        return [_load(Simulation, r, {"product_snapshot": {}}) for r in rows]

    def delete_simulation(self, simulation_id: str) -> None:
        with self._write() as cur:
            cur.execute("DELETE FROM simulations WHERE id = ?", (simulation_id,))

    # ----- evaluations --------------------------------------------------------
    def save_evaluation(self, ev: Evaluation) -> None:
        with self._write() as cur:
            cur.execute(
                """INSERT OR REPLACE INTO evaluations (simulation_id, customer_id, status, verdict,
                   purchase_interest, reason, main_concern, suggestion, feedback, error, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    ev.simulation_id, ev.customer_id, ev.status.value,
                    ev.verdict.value if ev.verdict else None, ev.purchase_interest,
                    ev.reason, ev.main_concern, ev.suggestion, ev.feedback, ev.error, ev.created_at,
                ),
            )

    def get_evaluations(self, simulation_id: str) -> list[Evaluation]:
        out = []
        for row in self._all("SELECT * FROM evaluations WHERE simulation_id = ?", (simulation_id,)):
            data = dict(row)
            data["status"] = EvaluationStatus(data["status"])
            data["verdict"] = Verdict(data["verdict"]) if data["verdict"] else None
            out.append(Evaluation(**data))
        return out

    # ----- aggregates ---------------------------------------------------------
    def overall_stats(self) -> dict[str, Any]:
        ok = self._scalar("SELECT COUNT(*) FROM evaluations WHERE status='ok'") or 0
        accepted = self._scalar(
            "SELECT COUNT(*) FROM evaluations WHERE status='ok' AND verdict='ACCEPT'"
        ) or 0
        return {
            "products": self._scalar("SELECT COUNT(*) FROM products") or 0,
            "populations": self._scalar("SELECT COUNT(*) FROM populations") or 0,
            "customers": self._scalar("SELECT COUNT(*) FROM customers") or 0,
            "simulations": self._scalar("SELECT COUNT(*) FROM simulations") or 0,
            "experiments": self._scalar("SELECT COUNT(*) FROM experiments") or 0,
            "evaluations": ok,
            "acceptance_rate": round(accepted / ok * 100, 1) if ok else None,
        }

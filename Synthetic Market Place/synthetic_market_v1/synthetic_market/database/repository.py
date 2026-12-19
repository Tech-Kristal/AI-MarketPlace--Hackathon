from __future__ import annotations

import sqlite3

from models.customer import Customer
from models.evaluation import EvaluationResult
from models.product import Product


class Repository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ---- products -------------------------------------------------------
    def upsert_product(self, product: Product) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO products (product_id, name, category, price, currency, data_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_id) DO UPDATE SET
                    name = excluded.name,
                    category = excluded.category,
                    price = excluded.price,
                    currency = excluded.currency,
                    data_json = excluded.data_json,
                    updated_at = datetime('now')
                """,
                (product.product_id, product.name, product.category, product.price,
                 product.currency, product.model_dump_json()),
            )
            self._conn.execute(
                "DELETE FROM product_images WHERE product_id = ?", (product.product_id,)
            )
            for path in product.image_paths:
                self._conn.execute(
                    "INSERT INTO product_images (product_id, file_path, source_url) VALUES (?, ?, ?)",
                    (product.product_id, path, product.source_url),
                )

    def get_product(self, product_id: str) -> Product | None:
        row = self._conn.execute(
            "SELECT data_json FROM products WHERE product_id = ?", (product_id,)
        ).fetchone()
        if not row:
            return None
        product = Product.model_validate_json(row["data_json"])
        if not product.image_paths:
            imgs = self.get_product_images(product_id)
            if imgs:
                product = product.model_copy(update={"image_paths": [i["file_path"] for i in imgs]})
        return product

    def list_products(self) -> list[Product]:
        rows = self._conn.execute("SELECT data_json FROM products ORDER BY product_id").fetchall()
        return [Product.model_validate_json(r["data_json"]) for r in rows]

    def delete_product(self, product_id: str) -> bool:
        """Delete a product and its dependent simulations, experiments, and image rows."""
        with self._conn:
            self._conn.execute("DELETE FROM product_images WHERE product_id = ?", (product_id,))
            self._conn.execute("DELETE FROM simulations WHERE product_id = ?", (product_id,))
            self._conn.execute("DELETE FROM experiments WHERE product_id = ?", (product_id,))
            cursor = self._conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
        return cursor.rowcount > 0

    def next_product_id(self) -> str:
        rows = self._conn.execute("SELECT product_id FROM products").fetchall()
        max_num = 0
        for row in rows:
            pid = str(row["product_id"])
            if pid.startswith("P") and pid[1:].isdigit():
                max_num = max(max_num, int(pid[1:]))
        return f"P{max_num + 1:03d}"

    def get_product_images(self, product_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM product_images WHERE product_id = ? ORDER BY id",
            (product_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- experiments and simulations -----------------------------------
    def get_or_create_experiment(self, product_id: str, name: str, price: float) -> int:
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO experiments (product_id, name, price) VALUES (?, ?, ?)",
                (product_id, name, price),
            )
        row = self._conn.execute(
            "SELECT id FROM experiments WHERE product_id = ? AND name = ?", (product_id, name)
        ).fetchone()
        return int(row["id"])

    def create_simulation(self, *, product_id: str, experiment_id: int | None,
                          provider: str, price: float, population_size: int) -> int:
        with self._conn:
            cursor = self._conn.execute(
                """INSERT INTO simulations (product_id, experiment_id, provider, price, population_size)
                   VALUES (?, ?, ?, ?, ?)""",
                (product_id, experiment_id, provider, price, population_size),
            )
        return int(cursor.lastrowid)

    def finish_simulation(self, simulation_id: int, status: str) -> None:
        with self._conn:
            self._conn.execute("UPDATE simulations SET status = ? WHERE id = ?", (status, simulation_id))

    def get_simulation(self, simulation_id: int) -> dict | None:
        row = self._conn.execute("SELECT * FROM simulations WHERE id = ?", (simulation_id,)).fetchone()
        return dict(row) if row else None

    def list_simulations(self, limit: int = 20) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM simulations ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def list_simulations_with_product(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            """
            SELECT s.*, p.name AS product_name, p.currency AS currency
            FROM simulations s
            LEFT JOIN products p ON p.product_id = s.product_id
            ORDER BY s.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def latest_completed_per_experiment(self, product_id: str) -> list[dict]:
        rows = self._conn.execute(
            """
            SELECT e.name AS name, e.price AS price, MAX(s.id) AS simulation_id
            FROM experiments e
            JOIN simulations s ON s.experiment_id = e.id
            WHERE e.product_id = ? AND s.status = 'completed'
            GROUP BY e.id
            ORDER BY e.price DESC
            """,
            (product_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- evaluations ---------------------------------------------------
    def save_group(
        self,
        simulation_id: int,
        customers_by_id: dict[str, Customer],
        evaluations: dict[str, EvaluationResult],
        failed: dict[str, str],
    ) -> int:
        """Store one batch's results. UNIQUE(simulation_id, customer_id) blocks duplicates."""
        rows: list[tuple] = []
        for customer_id, ev in evaluations.items():
            c = customers_by_id[customer_id]
            rows.append((
                simulation_id, customer_id, "ok", c.occupation, c.income_level,
                c.personality.price_sensitivity, c.personality.quality_priority,
                ev.decision.value, ev.purchase_interest, ev.reason, ev.main_concern,
                ev.suggestion, ev.feedback, None,
            ))
        for customer_id, error in failed.items():
            c = customers_by_id[customer_id]
            rows.append((
                simulation_id, customer_id, "failed", c.occupation, c.income_level,
                c.personality.price_sensitivity, c.personality.quality_priority,
                None, None, None, None, None, None, error[:500],
            ))
        if not rows:
            return 0
        with self._conn:
            cursor = self._conn.executemany(
                """INSERT OR IGNORE INTO evaluations (
                       simulation_id, customer_id, status, occupation, income_level,
                       price_sensitivity, quality_priority, decision, purchase_interest,
                       reason, main_concern, suggestion, feedback, error)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
        return cursor.rowcount

    def rows_for_simulation(self, simulation_id: int) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM evaluations WHERE simulation_id = ? ORDER BY customer_id",
            (simulation_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def counts(self) -> dict[str, int]:
        row = self._conn.execute(
            """SELECT
                 (SELECT COUNT(*) FROM products) AS products,
                 (SELECT COUNT(*) FROM simulations) AS simulations,
                 (SELECT COUNT(*) FROM evaluations WHERE status = 'ok') AS evaluations"""
        ).fetchone()
        return dict(row)

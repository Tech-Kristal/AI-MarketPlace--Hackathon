from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analysis.dataframe import to_dataframe
from analysis.metrics import compare_experiments
from config.settings import Settings
from database.db import connect
from database.repository import Repository
from engine.customer_loader import load_population
from engine.population import generate_population
from gui.theme import COLORS
from gui.widgets.chart_canvas import DarkChartCanvas, style_axes
from gui.workers import PriceExperimentWorker


class PriceExperimentsPage(QWidget):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._worker: PriceExperimentWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)

        cfg = QFrame()
        cfg.setObjectName("Card")
        cl = QVBoxLayout(cfg)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        hdr = QLabel("Compare Prices on the Same Customer Population")
        hdr.setObjectName("SectionTitle")
        cl.addWidget(hdr)

        r1 = QHBoxLayout()
        r1.setSpacing(12)
        self.product_combo = QComboBox()
        self.product_combo.currentIndexChanged.connect(self._load_existing_comparison)
        r1.addLayout(self._labeled("Product", self.product_combo), stretch=2)

        self.prices_input = QLineEdit()
        self.prices_input.setPlaceholderText("e.g. 50, 70, 90, 120")
        self.prices_input.setText("50, 80, 110, 140")
        r1.addLayout(self._labeled("Prices to Compare (comma-separated)", self.prices_input), stretch=2)

        self.pop_size_spin = QSpinBox()
        self.pop_size_spin.setRange(5, 500)
        self.pop_size_spin.setValue(40)
        r1.addLayout(self._labeled("Population Size", self.pop_size_spin), stretch=1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("MOCK (Rule-based)", "mock")
        self.mode_combo.addItem("GEMINI", "gemini")
        r1.addLayout(self._labeled("Mode", self.mode_combo), stretch=1)
        cl.addLayout(r1)

        row2 = QHBoxLayout()
        self.btn_run = QPushButton("Run Price Experiment")
        self.btn_run.setObjectName("PrimaryButton")
        self.btn_run.clicked.connect(self._on_run)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("DangerButton")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.status_label = QLabel("Select a product to view saved experiments or run a new batch.")
        self.status_label.setObjectName("MutedLabel")
        row2.addWidget(self.btn_run)
        row2.addWidget(self.btn_cancel)
        row2.addWidget(self.status_label, stretch=1)
        cl.addLayout(row2)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        cl.addWidget(self.progress)
        root.addWidget(cfg)

        # Comparison table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Experiment", "Price", "Evaluated", "Accept %", "Conditional %", "Reject %", "Avg Interest"]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMaximumHeight(190)
        root.addWidget(self.table)

        # Dual charts
        charts = QHBoxLayout()
        charts.setSpacing(14)
        self.rates_chart = DarkChartCanvas(width=4.5, height=3.1)
        self.interest_chart = DarkChartCanvas(width=4.5, height=3.1)
        charts.addWidget(self.rates_chart)
        charts.addWidget(self.interest_chart)
        root.addLayout(charts, stretch=1)

    def _labeled(self, text: str, widget: QWidget) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px; font-weight: 600;")
        box.addWidget(lbl)
        box.addWidget(widget)
        return box

    def refresh(self) -> None:
        prev = self.product_combo.currentData()
        self.product_combo.blockSignals(True)
        self.product_combo.clear()
        conn = connect(self.settings.db_path)
        try:
            products = Repository(conn).list_products()
        finally:
            conn.close()
        for p in products:
            self.product_combo.addItem(f"{p.product_id} — {p.name} ({p.currency})", p.product_id)
        if prev:
            idx = self.product_combo.findData(prev)
            if idx >= 0:
                self.product_combo.setCurrentIndex(idx)
        self.product_combo.blockSignals(False)
        self._load_existing_comparison()

    def _parse_prices(self) -> list[float]:
        raw = self.prices_input.text().replace(";", ",").split(",")
        prices: list[float] = []
        for token in raw:
            t = token.strip()
            if not t:
                continue
            val = float(t)
            if val <= 0:
                raise ValueError("All prices must be positive numbers.")
            if val not in prices:
                prices.append(val)
        if not prices:
            raise ValueError("Enter at least one price (e.g. 50, 80, 110).")
        return sorted(prices)

    def _on_run(self) -> None:
        pid = self.product_combo.currentData()
        if not pid:
            QMessageBox.warning(self, "No Product", "Please add or select a product first.")
            return
        try:
            prices = self._parse_prices()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Prices", str(exc))
            return

        mode = str(self.mode_combo.currentData())
        if mode == "gemini" and not self.settings.gemini_api_key:
            QMessageBox.warning(self, "API Key Missing", "GEMINI_API_KEY is not configured in .env.")
            return

        conn = connect(self.settings.db_path)
        try:
            product = Repository(conn).get_product(pid)
        finally:
            conn.close()
        if not product:
            return

        pop_path = self.settings.data_dir / "customers" / "population_seed42_200.json"
        count = self.pop_size_spin.value()
        if pop_path.exists():
            customers = load_population(pop_path)[:count]
        else:
            customers = generate_population(count, seed=42)

        self.btn_run.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress.setRange(0, len(customers))
        self.progress.setValue(0)
        self.status_label.setText(f"Starting {len(prices)} price tests ({mode.upper()})...")

        self._worker = PriceExperimentWorker(
            db_path=self.settings.db_path,
            settings=self.settings,
            product=product,
            customers=customers,
            prices=prices,
            mode=mode,
            parent=self,
        )
        self._worker.step_started.connect(
            lambda i, total, price: self.status_label.setText(f"Step {i}/{total}: testing price {price:g}...")
        )
        self._worker.step_progress.connect(
            lambda d, t: (self.progress.setRange(0, t), self.progress.setValue(d))
        )
        self._worker.finished_all.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_cancel(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self.btn_cancel.setEnabled(False)

    def _on_finished(self, results: list[dict]) -> None:
        self.btn_run.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.status_label.setText(f"Completed {len(results)} price experiment(s).")
        self._load_existing_comparison()

    def _on_failed(self, err: str) -> None:
        self.btn_run.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.status_label.setText(f"Error: {err}")
        QMessageBox.critical(self, "Experiment Error", err)

    def _load_existing_comparison(self) -> None:
        pid = self.product_combo.currentData()
        if not pid:
            self.table.setRowCount(0)
            self.rates_chart.show_empty("No product selected.")
            self.interest_chart.show_empty("No product selected.")
            return

        conn = connect(self.settings.db_path)
        try:
            repo = Repository(conn)
            experiments = {}
            for item in repo.latest_completed_per_experiment(pid):
                df = to_dataframe(repo.rows_for_simulation(item["simulation_id"]))
                experiments[item["name"]] = (item["price"], df)
        finally:
            conn.close()

        if not experiments:
            self.table.setRowCount(0)
            self.rates_chart.show_empty("No completed price experiments for this product yet.")
            self.interest_chart.show_empty("Run a price experiment above to compare results.")
            return

        comp = compare_experiments(experiments).sort_values("price").reset_index(drop=True)
        self.table.setRowCount(len(comp))
        for r, row in enumerate(comp.itertuples(index=False)):
            for c, val in enumerate(row):
                self.table.setItem(r, c, QTableWidgetItem("" if pd.isna(val) else str(val)))

        prices = list(comp["price"])
        ax = self.rates_chart.clear_and_axes()
        style_axes(ax, title="Decision Rates vs Price", xlabel="Price", ylabel="Rate (%)")
        ax.plot(prices, comp["accept_rate"], marker="o", color=COLORS["accept"], label="Accept %", linewidth=2)
        ax.plot(prices, comp["conditional_rate"], marker="s", color=COLORS["conditional"], label="Conditional %", linewidth=2)
        ax.plot(prices, comp["reject_rate"], marker="^", color=COLORS["reject"], label="Reject %", linewidth=2)
        ax.set_ylim(-5, 105)
        ax.legend(facecolor=COLORS["bg_surface_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_primary"])
        self.rates_chart.fig.tight_layout()
        self.rates_chart.draw()

        ax2 = self.interest_chart.clear_and_axes()
        style_axes(ax2, title="Avg Purchase Interest vs Price", xlabel="Price", ylabel="Interest (0–100)")
        ax2.plot(prices, comp["average_interest"], marker="o", color=COLORS["accent"], linewidth=2.5)
        ax2.set_ylim(0, 105)
        self.interest_chart.fig.tight_layout()
        self.interest_chart.draw()

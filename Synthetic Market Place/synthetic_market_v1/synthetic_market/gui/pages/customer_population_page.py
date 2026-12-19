from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from engine.customer_loader import load_population, save_population
from engine.population import generate_population
from gui.theme import COLORS
from gui.widgets.chart_canvas import DarkChartCanvas, style_axes
from gui.widgets.kpi_card import KpiCard


class CustomerPopulationPage(QWidget):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)

        # Controls card
        ctrl = QFrame()
        ctrl.setObjectName("Card")
        cl = QHBoxLayout(ctrl)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(12)

        cl.addWidget(QLabel("Population File:"))
        self.file_combo = QComboBox()
        self.file_combo.setMinimumWidth(240)
        self.file_combo.currentIndexChanged.connect(self._load_selected)
        cl.addWidget(self.file_combo, stretch=1)

        cl.addWidget(QLabel("Count:"))
        self.gen_count = QSpinBox()
        self.gen_count.setRange(1, 500)
        self.gen_count.setValue(200)
        cl.addWidget(self.gen_count)

        cl.addWidget(QLabel("Seed:"))
        self.gen_seed = QSpinBox()
        self.gen_seed.setRange(0, 999999)
        self.gen_seed.setValue(42)
        cl.addWidget(self.gen_seed)

        btn_gen = QPushButton("Generate & Save")
        btn_gen.setObjectName("PrimaryButton")
        btn_gen.clicked.connect(self._on_generate)
        cl.addWidget(btn_gen)
        root.addWidget(ctrl)

        # KPIs
        kpis = QHBoxLayout()
        kpis.setSpacing(12)
        self.kpi_total = KpiCard("Customers", "0", "Unique personality profiles", COLORS["text_primary"])
        self.kpi_budget = KpiCard("Median Budget", "—", "Simulated USD budget", COLORS["accept"])
        self.kpi_income = KpiCard("Middle Income %", "—", "Share of population", COLORS["info"])
        self.kpi_ps = KpiCard("Avg Price Sensitivity", "—", "Scale 0.0–1.0", COLORS["conditional"])
        for k in (self.kpi_total, self.kpi_budget, self.kpi_income, self.kpi_ps):
            kpis.addWidget(k)
        root.addLayout(kpis)

        # Charts
        charts = QHBoxLayout()
        charts.setSpacing(14)
        self.income_chart = DarkChartCanvas(width=4.0, height=2.6)
        self.occ_chart = DarkChartCanvas(width=5.0, height=2.6)
        charts.addWidget(self.income_chart, stretch=2)
        charts.addWidget(self.occ_chart, stretch=3)
        root.addLayout(charts)

        # Table preview
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Name", "Occupation", "Income", "Budget", "Price Sens.", "Decision Style"]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, stretch=1)

    def refresh(self) -> None:
        prev = self.file_combo.currentData()
        self.file_combo.blockSignals(True)
        self.file_combo.clear()
        cust_dir = self.settings.data_dir / "customers"
        if cust_dir.exists():
            for fp in sorted(cust_dir.glob("*.json")):
                self.file_combo.addItem(fp.name, str(fp))
        if prev:
            idx = self.file_combo.findData(prev)
            if idx >= 0:
                self.file_combo.setCurrentIndex(idx)
        self.file_combo.blockSignals(False)
        self._load_selected()

    def _on_generate(self) -> None:
        count = self.gen_count.value()
        seed = self.gen_seed.value()
        try:
            customers = generate_population(count, seed=seed)
            out = self.settings.data_dir / "customers" / f"population_seed{seed}_{count}.json"
            save_population(customers, out)
        except Exception as exc:
            QMessageBox.critical(self, "Generation Error", str(exc))
            return
        QMessageBox.information(self, "Population Saved", f"Saved {len(customers)} customers to:\n{out.name}")
        self.refresh()
        idx = self.file_combo.findData(str(out))
        if idx >= 0:
            self.file_combo.setCurrentIndex(idx)

    def _load_selected(self) -> None:
        fp = self.file_combo.currentData()
        if not fp or not Path(fp).exists():
            self.table.setRowCount(0)
            self.income_chart.show_empty("No population file found.")
            self.occ_chart.show_empty("Click 'Generate & Save' above.")
            return
        try:
            customers = load_population(Path(fp))
        except Exception as exc:
            QMessageBox.warning(self, "Load Error", str(exc))
            return

        rows = [
            {
                "id": c.id,
                "name": c.name,
                "occupation": c.occupation,
                "income_level": c.income_level,
                "budget": c.budget,
                "price_sensitivity": c.personality.price_sensitivity,
                "decision_style": c.decision_style,
            }
            for c in customers
        ]
        df = pd.DataFrame(rows)
        self.kpi_total.set_value(str(len(customers)))
        self.kpi_budget.set_value(f"${df['budget'].median():,.0f}")
        mid_pct = round(100 * (df["income_level"] == "middle").mean(), 1)
        self.kpi_income.set_value(f"{mid_pct}%")
        self.kpi_ps.set_value(f"{df['price_sensitivity'].mean():.2f}")

        # Income bar chart
        inc = df["income_level"].value_counts().reindex(["low", "middle", "high"], fill_value=0)
        ax = self.income_chart.clear_and_axes()
        style_axes(ax, title="Income Level Distribution", ylabel="Customers")
        ax.bar(inc.index, inc.values, color=[COLORS["conditional"], COLORS["info"], COLORS["accept"]], width=0.55)
        self.income_chart.fig.tight_layout()
        self.income_chart.draw()

        # Occupation chart
        occ = df["occupation"].value_counts().head(8)
        ax2 = self.occ_chart.clear_and_axes()
        style_axes(ax2, title="Top Occupations", xlabel="Customers")
        ax2.barh(occ.index[::-1], occ.values[::-1], color=COLORS["accent"], height=0.65)
        self.occ_chart.fig.tight_layout()
        self.occ_chart.draw()

        preview = customers[:100]
        self.table.setRowCount(len(preview))
        for r, c in enumerate(preview):
            vals = [
                c.id,
                c.name,
                c.occupation,
                c.income_level,
                f"${c.budget:,.0f}",
                f"{c.personality.price_sensitivity:.2f}",
                c.decision_style,
            ]
            for col, v in enumerate(vals):
                self.table.setItem(r, col, QTableWidgetItem(v))

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analysis.dataframe import to_dataframe
from analysis.metrics import summary
from config.settings import Settings
from database.db import connect
from database.repository import Repository
from gui.theme import COLORS
from gui.widgets.chart_canvas import DarkChartCanvas, style_axes
from gui.widgets.kpi_card import KpiCard


class DashboardPage(QWidget):
    navigate_requested = Signal(str)
    open_simulation_results = Signal(int)

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(16)

        # ---- KPI Row (compact, real DB data) ----
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_products = KpiCard("Total Products", "0", "Saved in library", COLORS["text_primary"])
        self.kpi_sims = KpiCard("Total Simulations", "0", "Recorded runs", COLORS["text_primary"])
        self.kpi_accept = KpiCard("Avg Acceptance Rate", "—", "Across completed runs", COLORS["accept"])
        self.kpi_interest = KpiCard("Avg Purchase Interest", "—", "Scale 0–100", COLORS["text_primary"])
        for card in (self.kpi_products, self.kpi_sims, self.kpi_accept, self.kpi_interest):
            kpi_row.addWidget(card)
        root.addLayout(kpi_row)

        # ---- Charts Row: Decision Distribution + Simulation Activity ----
        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)

        dist_card = QFrame()
        dist_card.setObjectName("Card")
        dl = QVBoxLayout(dist_card)
        dl.setContentsMargins(16, 12, 16, 12)
        dl.setSpacing(6)
        dist_hdr = QHBoxLayout()
        self.chart_title = QLabel("Decision Distribution")
        self.chart_title.setObjectName("SectionTitle")
        self.chart_meta = QLabel("")
        self.chart_meta.setObjectName("MutedLabel")
        dist_hdr.addWidget(self.chart_title)
        dist_hdr.addStretch()
        dist_hdr.addWidget(self.chart_meta)
        dl.addLayout(dist_hdr)
        self.chart = DarkChartCanvas(width=4.4, height=2.55)
        dl.addWidget(self.chart)
        charts_row.addWidget(dist_card, stretch=2)

        act_card = QFrame()
        act_card.setObjectName("Card")
        al = QVBoxLayout(act_card)
        al.setContentsMargins(16, 12, 16, 12)
        al.setSpacing(6)
        act_hdr = QHBoxLayout()
        act_title = QLabel("Simulation Activity Overview")
        act_title.setObjectName("SectionTitle")
        act_meta = QLabel("Acceptance % by run")
        act_meta.setObjectName("MutedLabel")
        act_hdr.addWidget(act_title)
        act_hdr.addStretch()
        act_hdr.addWidget(act_meta)
        al.addLayout(act_hdr)
        self.activity_chart = DarkChartCanvas(width=5.4, height=2.55)
        al.addWidget(self.activity_chart)
        charts_row.addWidget(act_card, stretch=3)

        root.addLayout(charts_row)

        # ---- Bottom Row: Recent Simulations Table + Right Rail (Products + Actions) ----
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)

        table_card = QFrame()
        table_card.setObjectName("Card")
        t_layout = QVBoxLayout(table_card)
        t_layout.setContentsMargins(16, 12, 16, 12)
        t_layout.setSpacing(10)

        t_hdr_row = QHBoxLayout()
        t_hdr = QLabel("Recent Simulations")
        t_hdr.setObjectName("SectionTitle")
        t_hdr_hint = QLabel("Double-click a row to open report")
        t_hdr_hint.setObjectName("MutedLabel")
        t_hdr_row.addWidget(t_hdr)
        t_hdr_row.addStretch()
        t_hdr_row.addWidget(t_hdr_hint)
        t_layout.addLayout(t_hdr_row)

        self.sim_table = QTableWidget(0, 6)
        self.sim_table.setHorizontalHeaderLabels(["ID", "Product", "Price", "Source", "Customers", "Status"])
        self.sim_table.setAlternatingRowColors(True)
        self.sim_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sim_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sim_table.verticalHeader().setVisible(False)
        self.sim_table.setShowGrid(False)
        hdr = self.sim_table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.sim_table.cellDoubleClicked.connect(self._on_row_double_click)
        t_layout.addWidget(self.sim_table)
        bottom_row.addWidget(table_card, stretch=3)

        # Right rail: Recent Products + Quick Actions
        rail = QVBoxLayout()
        rail.setSpacing(12)

        prod_card = QFrame()
        prod_card.setObjectName("Card")
        pl = QVBoxLayout(prod_card)
        pl.setContentsMargins(16, 12, 16, 12)
        pl.setSpacing(8)
        ph_row = QHBoxLayout()
        ph = QLabel("Recent Products")
        ph.setObjectName("SectionTitle")
        btn_all_p = QPushButton("View all")
        btn_all_p.setObjectName("GhostButton")
        btn_all_p.clicked.connect(lambda: self.navigate_requested.emit("product_library"))
        ph_row.addWidget(ph)
        ph_row.addStretch()
        ph_row.addWidget(btn_all_p)
        pl.addLayout(ph_row)

        self.recent_products_box = QVBoxLayout()
        self.recent_products_box.setSpacing(6)
        pl.addLayout(self.recent_products_box)
        pl.addStretch()
        rail.addWidget(prod_card, stretch=1)

        qa_card = QFrame()
        qa_card.setObjectName("Card")
        ql = QVBoxLayout(qa_card)
        ql.setContentsMargins(16, 12, 16, 12)
        ql.setSpacing(8)
        qt = QLabel("Quick Actions")
        qt.setObjectName("SectionTitle")
        ql.addWidget(qt)

        qa_grid = QHBoxLayout()
        qa_grid.setSpacing(8)
        btn_add = QPushButton("Add Product")
        btn_add.clicked.connect(lambda: self.navigate_requested.emit("add_product"))
        btn_exp = QPushButton("Price Test")
        btn_exp.clicked.connect(lambda: self.navigate_requested.emit("price_experiments"))
        btn_res = QPushButton("Results")
        btn_res.clicked.connect(lambda: self.navigate_requested.emit("market_results"))
        for b in (btn_add, btn_exp, btn_res):
            qa_grid.addWidget(b)
        ql.addLayout(qa_grid)
        rail.addWidget(qa_card)

        bottom_row.addLayout(rail, stretch=2)
        root.addLayout(bottom_row, stretch=1)

    def refresh(self) -> None:
        conn = connect(self.settings.db_path)
        try:
            repo = Repository(conn)
            counts = repo.counts()
            products = repo.list_products()
            sims = repo.list_simulations_with_product(limit=12)

            self.kpi_products.set_value(str(counts["products"]), "Saved in catalog")
            self.kpi_sims.set_value(str(counts["simulations"]), f"{counts['evaluations']:,} evaluations")

            # Compute real averages across completed simulations
            accept_rates: list[float] = []
            interests: list[float] = []
            activity_points: list[tuple[str, float, float]] = []

            latest_summary = None
            latest_sim = sims[0] if sims else None

            for sim in reversed(sims):
                df_s = to_dataframe(repo.rows_for_simulation(int(sim["id"])))
                sm = summary(df_s)
                if sm["evaluated"] > 0:
                    if sm["acceptance_rate"] is not None:
                        accept_rates.append(float(sm["acceptance_rate"]))
                    if sm["average_purchase_interest"] is not None:
                        interests.append(float(sm["average_purchase_interest"]))
                    activity_points.append((
                        f"#{sim['id']}",
                        float(sm["acceptance_rate"] or 0.0),
                        float(sm["average_purchase_interest"] or 0.0),
                    ))
                if latest_sim and sim["id"] == latest_sim["id"]:
                    latest_summary = sm

            if accept_rates:
                avg_acc = round(sum(accept_rates) / len(accept_rates), 1)
                self.kpi_accept.set_value(f"{avg_acc}%", f"Avg of {len(accept_rates)} runs", COLORS["accept"])
            else:
                self.kpi_accept.set_value("—", "No completed runs", COLORS["text_muted"])

            if interests:
                avg_int = round(sum(interests) / len(interests), 1)
                self.kpi_interest.set_value(f"{avg_int}", "Scale 0–100", COLORS["text_primary"])
            else:
                self.kpi_interest.set_value("—", "No completed runs", COLORS["text_muted"])

            # Populate recent simulations table
            self.sim_table.setRowCount(len(sims))
            for r, sim in enumerate(sims):
                provider = "MOCK" if sim["provider"] == "mock" else str(sim["provider"]).upper()
                curr = sim.get("currency") or ""
                vals = [
                    f"#{sim['id']}",
                    str(sim.get("product_name") or sim["product_id"]),
                    f"{sim['price']:g} {curr}".strip(),
                    provider,
                    str(sim["population_size"]),
                    str(sim["status"]).capitalize(),
                ]
                for c, val in enumerate(vals):
                    item = QTableWidgetItem(val)
                    item.setData(Qt.ItemDataRole.UserRole, int(sim["id"]))
                    if c == 3:
                        item.setForeground(QColor(COLORS["conditional"] if sim["provider"] == "mock" else COLORS["info"]))
                    elif c == 5:
                        st = sim["status"]
                        col = COLORS["accept"] if st == "completed" else (COLORS["conditional"] if st == "cancelled" else COLORS["reject"])
                        item.setForeground(QColor(col))
                    self.sim_table.setItem(r, c, item)

            # Decision Distribution chart (latest simulation)
            if latest_sim and latest_summary and latest_summary["evaluated"] > 0:
                mode_tag = "MOCK" if latest_sim["provider"] == "mock" else latest_sim["provider"].upper()
                self.chart_meta.setText(f"Run #{latest_sim['id']} · {mode_tag}")
                ax = self.chart.clear_and_axes()
                style_axes(ax, ylabel="Customers")
                labels = ["Accept", "Conditional", "Reject"]
                values = [
                    latest_summary["counts"]["ACCEPT"],
                    latest_summary["counts"]["CONDITIONAL"],
                    latest_summary["counts"]["REJECT"],
                ]
                colors = [COLORS["accept"], COLORS["conditional"], COLORS["reject"]]
                bars = ax.bar(labels, values, color=colors, width=0.48, edgecolor="none")
                top = max(values) or 1
                ax.set_ylim(0, top * 1.22)
                for bar, val in zip(bars, values):
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        val + top * 0.04,
                        str(val),
                        ha="center", va="bottom",
                        color=COLORS["text_primary"], fontsize=9, fontweight="semibold",
                    )
                self.chart.fig.tight_layout(pad=1.1)
                self.chart.draw()
            else:
                self.chart_meta.setText("")
                self.chart.show_empty("No completed simulations yet.\nRun a simulation to inspect decisions.")

            # Simulation Activity Overview chart
            if activity_points:
                ax2 = self.activity_chart.clear_and_axes()
                style_axes(ax2, ylabel="Percent / Score")
                xs = [p[0] for p in activity_points]
                acc_vals = [p[1] for p in activity_points]
                int_vals = [p[2] for p in activity_points]
                ax2.plot(xs, acc_vals, marker="o", markersize=4.5, linewidth=1.8, color=COLORS["accept"], label="Accept %")
                ax2.plot(xs, int_vals, marker="s", markersize=4, linewidth=1.5, linestyle="--", color=COLORS["info"], label="Avg Interest")
                ax2.set_ylim(0, 105)
                ax2.legend(
                    loc="upper right",
                    frameon=True,
                    facecolor=COLORS["bg_elevated"],
                    edgecolor=COLORS["border"],
                    labelcolor=COLORS["text_secondary"],
                    fontsize=8,
                )
                self.activity_chart.fig.tight_layout(pad=1.1)
                self.activity_chart.draw()
            else:
                self.activity_chart.show_empty("Run simulations to track acceptance trends.")

            # Recent Products list
            while self.recent_products_box.count():
                item = self.recent_products_box.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            if not products:
                empty_lbl = QLabel("No products saved yet.")
                empty_lbl.setObjectName("MutedLabel")
                self.recent_products_box.addWidget(empty_lbl)
            else:
                for p in products[:4]:
                    row_frame = QFrame()
                    row_frame.setObjectName("SubCard")
                    rl = QHBoxLayout(row_frame)
                    rl.setContentsMargins(10, 7, 10, 7)
                    rl.setSpacing(8)
                    name_col = QVBoxLayout()
                    name_col.setSpacing(1)
                    nm = QLabel(p.name)
                    nm.setStyleSheet(f"color: {COLORS['text_primary']}; font-weight: 600; font-size: 12px;")
                    cat = QLabel(f"{p.product_id} · {p.category}")
                    cat.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10.5px;")
                    name_col.addWidget(nm)
                    name_col.addWidget(cat)
                    rl.addLayout(name_col)
                    rl.addStretch()
                    price_lbl = QLabel(f"{p.price:g} {p.currency}")
                    price_lbl.setStyleSheet(f"color: {COLORS['accept']}; font-weight: 600; font-size: 12px;")
                    rl.addWidget(price_lbl)
                    self.recent_products_box.addWidget(row_frame)
        finally:
            conn.close()

    def _on_row_double_click(self, row: int, _col: int) -> None:
        item = self.sim_table.item(row, 0)
        if item:
            sim_id = item.data(Qt.ItemDataRole.UserRole)
            if sim_id is not None:
                self.open_simulation_results.emit(int(sim_id))

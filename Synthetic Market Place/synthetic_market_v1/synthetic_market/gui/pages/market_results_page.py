from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from analysis.dataframe import add_price_sensitivity_band, to_dataframe
from analysis.metrics import common_suggestions, rejection_concerns, segment_acceptance, summary
from analysis.reports import build_report, export_csv
from config.settings import Settings
from database.db import connect
from database.repository import Repository
from gui.theme import COLORS
from gui.widgets.chart_canvas import DarkChartCanvas, style_axes
from gui.widgets.kpi_card import KpiCard


class MarketResultsPage(QWidget):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._current_df: pd.DataFrame = to_dataframe([])
        self._current_sim: dict | None = None
        self._current_product = None
        self._current_segments: dict[str, pd.DataFrame] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)

        # Top selector & export bar
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(QLabel("Simulation:"))
        self.sim_combo = QComboBox()
        self.sim_combo.setMinimumWidth(340)
        self.sim_combo.currentIndexChanged.connect(self._on_sim_selected)
        top.addWidget(self.sim_combo, stretch=1)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.refresh)
        top.addWidget(btn_refresh)

        self.btn_export_csv = QPushButton("Export CSV")
        self.btn_export_csv.clicked.connect(self._on_export_csv)
        self.btn_export_md = QPushButton("Export Markdown Report")
        self.btn_export_md.setObjectName("PrimaryButton")
        self.btn_export_md.clicked.connect(self._on_export_md)
        top.addWidget(self.btn_export_csv)
        top.addWidget(self.btn_export_md)
        root.addLayout(top)

        # Source badge banner
        self.source_banner = QFrame()
        self.source_banner.setObjectName("SubCard")
        sbl = QHBoxLayout(self.source_banner)
        sbl.setContentsMargins(14, 8, 14, 8)
        self.source_label = QLabel("Select a simulation to view results.")
        self.source_label.setWordWrap(True)
        sbl.addWidget(self.source_label)
        root.addWidget(self.source_banner)

        # KPI cards
        kpis = QHBoxLayout()
        kpis.setSpacing(12)
        self.kpi_accept = KpiCard("Acceptance Rate", "—", "", COLORS["accept"])
        self.kpi_cond = KpiCard("Conditional Rate", "—", "", COLORS["conditional"])
        self.kpi_reject = KpiCard("Rejection Rate", "—", "", COLORS["reject"])
        self.kpi_interest = KpiCard("Avg Purchase Interest", "—", "Scale 0–100", COLORS["text_primary"])
        for c in (self.kpi_accept, self.kpi_cond, self.kpi_reject, self.kpi_interest):
            kpis.addWidget(c)
        root.addLayout(kpis)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview_tab(), "Overview Charts")
        self.tabs.addTab(self._build_segments_tab(), "Segment Analysis")
        self.tabs.addTab(self._build_objections_tab(), "Objections && Suggestions")
        self.tabs.addTab(self._build_feedback_tab(), "Customer Feedback")
        root.addWidget(self.tabs, stretch=1)

    def _build_overview_tab(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)
        self.decision_chart = DarkChartCanvas(width=4.5, height=3.4)
        self.interest_chart = DarkChartCanvas(width=4.5, height=3.4)
        layout.addWidget(self.decision_chart)
        layout.addWidget(self.interest_chart)
        return w

    def _build_segments_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Segment by:"))
        self.seg_combo = QComboBox()
        self.seg_combo.addItem("Occupation", "occupation")
        self.seg_combo.addItem("Income Level", "income_level")
        self.seg_combo.addItem("Price Sensitivity Band", "price_sensitivity_band")
        self.seg_combo.currentIndexChanged.connect(self._render_segment_view)
        bar.addWidget(self.seg_combo)
        bar.addStretch()
        layout.addLayout(bar)

        split = QHBoxLayout()
        self.seg_table = QTableWidget(0, 5)
        self.seg_table.setHorizontalHeaderLabels(
            ["Segment", "Evaluated", "Accept %", "Reject %", "Avg Interest"]
        )
        self.seg_table.setAlternatingRowColors(True)
        self.seg_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.seg_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.seg_table.verticalHeader().setVisible(False)
        split.addWidget(self.seg_table, stretch=1)

        self.seg_chart = DarkChartCanvas(width=4.5, height=3.2)
        split.addWidget(self.seg_chart, stretch=1)
        layout.addLayout(split, stretch=1)
        return w

    def _build_objections_tab(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)

        left = QVBoxLayout()
        left.addWidget(QLabel("Most Common Rejection Concerns"))
        self.concerns_table = QTableWidget(0, 2)
        self.concerns_table.setHorizontalHeaderLabels(["Concern", "Count"])
        self.concerns_table.setAlternatingRowColors(True)
        self.concerns_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.concerns_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.concerns_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.concerns_table.verticalHeader().setVisible(False)
        left.addWidget(self.concerns_table)
        layout.addLayout(left, stretch=1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Top Suggestions (Non-Accepting Customers)"))
        self.suggestions_table = QTableWidget(0, 2)
        self.suggestions_table.setHorizontalHeaderLabels(["Suggestion", "Count"])
        self.suggestions_table.setAlternatingRowColors(True)
        self.suggestions_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.suggestions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.suggestions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.suggestions_table.verticalHeader().setVisible(False)
        right.addWidget(self.suggestions_table)
        layout.addLayout(right, stretch=1)
        return w

    def _build_feedback_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        fbar = QHBoxLayout()
        self.fb_search = QLineEdit()
        self.fb_search.setPlaceholderText("Search feedback, reason, concern, or customer ID...")
        self.fb_search.textChanged.connect(self._render_feedback_table)
        self.fb_filter = QComboBox()
        self.fb_filter.addItems(["ALL", "ACCEPT", "CONDITIONAL", "REJECT", "FAILED"])
        self.fb_filter.currentIndexChanged.connect(self._render_feedback_table)
        fbar.addWidget(self.fb_search, stretch=1)
        fbar.addWidget(self.fb_filter)
        layout.addLayout(fbar)

        self.fb_table = QTableWidget(0, 7)
        self.fb_table.setHorizontalHeaderLabels(
            ["Customer", "Occupation", "Income", "Decision", "Interest", "Main Concern", "Feedback / Reason"]
        )
        self.fb_table.setAlternatingRowColors(True)
        self.fb_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.fb_table.verticalHeader().setVisible(False)
        hdr = self.fb_table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)
        layout.addWidget(self.fb_table, stretch=1)
        return w

    # ------------------------------------------------------------------
    # Data loading & rendering
    # ------------------------------------------------------------------
    def refresh(self, select_sim_id: int | None = None) -> None:
        prev_id = select_sim_id if select_sim_id is not None else self.sim_combo.currentData()
        self.sim_combo.blockSignals(True)
        self.sim_combo.clear()
        conn = connect(self.settings.db_path)
        try:
            sims = Repository(conn).list_simulations_with_product(limit=100)
        finally:
            conn.close()

        for s in sims:
            mode_tag = "MOCK" if s["provider"] == "mock" else s["provider"].upper()
            pname = s.get("product_name") or s["product_id"]
            curr = s.get("currency") or ""
            label = f"Sim #{s['id']} [{mode_tag}] — {pname} @ {s['price']:g} {curr} ({s['status']})"
            self.sim_combo.addItem(label, int(s["id"]))

        if prev_id is not None:
            idx = self.sim_combo.findData(int(prev_id))
            if idx >= 0:
                self.sim_combo.setCurrentIndex(idx)
        self.sim_combo.blockSignals(False)
        self._on_sim_selected()

    def _on_sim_selected(self) -> None:
        sim_id = self.sim_combo.currentData()
        if sim_id is None:
            self._current_sim = None
            self._current_product = None
            self._current_df = to_dataframe([])
            self._current_segments = {}
            self.source_label.setText("No simulations found yet. Run one in Simulation Center.")
            self.kpi_accept.set_value("—")
            self.kpi_cond.set_value("—")
            self.kpi_reject.set_value("—")
            self.kpi_interest.set_value("—")
            self.decision_chart.show_empty("No simulation selected.")
            self.interest_chart.show_empty("No simulation selected.")
            self.seg_chart.show_empty("No simulation selected.")
            return

        conn = connect(self.settings.db_path)
        try:
            repo = Repository(conn)
            sim = repo.get_simulation(int(sim_id))
            product = repo.get_product(sim["product_id"]) if sim else None
            rows = repo.rows_for_simulation(int(sim_id))
        finally:
            conn.close()

        self._current_sim = sim
        self._current_product = product
        df = add_price_sensitivity_band(to_dataframe(rows))
        self._current_df = df
        self._current_segments = {
            "occupation": segment_acceptance(df, "occupation"),
            "income_level": segment_acceptance(df, "income_level"),
            "price_sensitivity_band": segment_acceptance(df, "price_sensitivity_band"),
        }

        if sim["provider"] == "mock":
            self.source_banner.setObjectName("MockBanner")
            self.source_label.setText(
                f"[MOCK] Rule-based simulation (NOT Gemini) — Sim #{sim['id']} | "
                f"Price: {sim['price']:g} {product.currency if product else ''} | "
                f"Population: {sim['population_size']} | Status: {sim['status']}"
            )
        else:
            self.source_banner.setObjectName("GeminiBanner")
            self.source_label.setText(
                f"[GEMINI] AI evaluations — Sim #{sim['id']} | "
                f"Price: {sim['price']:g} {product.currency if product else ''} | "
                f"Population: {sim['population_size']} | Status: {sim['status']}"
            )
        self.source_banner.style().unpolish(self.source_banner)
        self.source_banner.style().polish(self.source_banner)

        s = summary(df)
        self.kpi_accept.set_value(
            f"{s['acceptance_rate']}%" if s["acceptance_rate"] is not None else "n/a",
            f"{s['counts']['ACCEPT']} customers",
        )
        self.kpi_cond.set_value(
            f"{s['conditional_rate']}%" if s["conditional_rate"] is not None else "n/a",
            f"{s['counts']['CONDITIONAL']} customers",
        )
        self.kpi_reject.set_value(
            f"{s['rejection_rate']}%" if s["rejection_rate"] is not None else "n/a",
            f"{s['counts']['REJECT']} customers",
        )
        self.kpi_interest.set_value(
            f"{s['average_purchase_interest']}" if s["average_purchase_interest"] is not None else "n/a",
            f"{s['evaluated']} evaluated • {s['failed']} failed",
        )

        self._render_overview_charts(s, df)
        self._render_segment_view()
        self._render_objections(df)
        self._render_feedback_table()

    def _render_overview_charts(self, s: dict, df: pd.DataFrame) -> None:
        if s["evaluated"] == 0:
            self.decision_chart.show_empty("No successful evaluations.")
            self.interest_chart.show_empty("No successful evaluations.")
            return

        # Decision bar chart
        ax = self.decision_chart.clear_and_axes()
        style_axes(ax, title="Customer Decisions", ylabel="Count")
        labels = ["Accept", "Conditional", "Reject"]
        vals = [s["counts"]["ACCEPT"], s["counts"]["CONDITIONAL"], s["counts"]["REJECT"]]
        colors = [COLORS["accept"], COLORS["conditional"], COLORS["reject"]]
        bars = ax.bar(labels, vals, color=colors, width=0.52)
        top = max(vals) or 1
        ax.set_ylim(0, top * 1.28)
        for bar, v in zip(bars, vals):
            pct = round(100 * v / s["evaluated"], 1)
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + top * 0.035,
                f"{v}\n({pct}%)",
                ha="center", va="bottom",
                color=COLORS["text_primary"], fontsize=9, fontweight="bold",
            )
        self.decision_chart.fig.tight_layout()
        self.decision_chart.draw()

        # Purchase interest histogram
        ok = df[df["status"] == "ok"]
        scores = pd.to_numeric(ok["purchase_interest"], errors="coerce").dropna()
        ax2 = self.interest_chart.clear_and_axes()
        style_axes(ax2, title="Purchase Interest Distribution", xlabel="Score (0–100)", ylabel="Customers")
        ax2.hist(scores, bins=10, range=(0, 100), color=COLORS["accent"], edgecolor=COLORS["bg_surface"], alpha=0.9)
        self.interest_chart.fig.tight_layout()
        self.interest_chart.draw()

    def _render_segment_view(self) -> None:
        by = self.seg_combo.currentData()
        seg_df = self._current_segments.get(by, pd.DataFrame())
        self.seg_table.setRowCount(len(seg_df))
        for r, row in enumerate(seg_df.itertuples(index=False)):
            for c, val in enumerate(row):
                self.seg_table.setItem(r, c, QTableWidgetItem("" if pd.isna(val) else str(val)))

        if seg_df.empty:
            self.seg_chart.show_empty("No segment data.")
            return
        ax = self.seg_chart.clear_and_axes()
        style_axes(ax, title=f"Accept % by {by.replace('_', ' ').title()}", xlabel="Acceptance Rate (%)")
        y_labels = [str(v) for v in seg_df[by]][::-1]
        y_vals = [float(v) for v in seg_df["accept_rate"]][::-1]
        ax.barh(y_labels, y_vals, color=COLORS["accept"], height=0.6)
        ax.set_xlim(0, 105)
        ax.grid(axis="x", color="#242A34", linestyle="-", linewidth=0.6, alpha=0.8)
        self.seg_chart.fig.tight_layout()
        self.seg_chart.draw()

    def _render_objections(self, df: pd.DataFrame) -> None:
        concerns = rejection_concerns(df, top=10)
        self.concerns_table.setRowCount(len(concerns))
        for r, (text, count) in enumerate(concerns):
            self.concerns_table.setItem(r, 0, QTableWidgetItem(text))
            self.concerns_table.setItem(r, 1, QTableWidgetItem(str(count)))

        suggestions = common_suggestions(df, top=10)
        self.suggestions_table.setRowCount(len(suggestions))
        for r, (text, count) in enumerate(suggestions):
            self.suggestions_table.setItem(r, 0, QTableWidgetItem(text))
            self.suggestions_table.setItem(r, 1, QTableWidgetItem(str(count)))

    def _render_feedback_table(self) -> None:
        df = self._current_df
        if df.empty:
            self.fb_table.setRowCount(0)
            return
        flt = self.fb_filter.currentText()
        q = self.fb_search.text().strip().lower()
        view = df.copy()
        if flt == "FAILED":
            view = view[view["status"] == "failed"]
        elif flt != "ALL":
            view = view[view["decision"] == flt]

        rows_to_show = []
        for row in view.itertuples(index=False):
            fb = row.error if row.status == "failed" else (row.feedback or row.reason or "")
            concern = "" if pd.isna(row.main_concern) else str(row.main_concern)
            haystack = f"{row.customer_id} {row.occupation} {concern} {fb} {row.reason}".lower()
            if q and q not in haystack:
                continue
            rows_to_show.append((
                str(row.customer_id),
                str(row.occupation or ""),
                str(row.income_level or ""),
                "FAILED" if row.status == "failed" else str(row.decision or ""),
                "" if pd.isna(row.purchase_interest) else str(int(row.purchase_interest)),
                concern,
                str(fb or ""),
            ))

        self.fb_table.setRowCount(len(rows_to_show))
        for r, vals in enumerate(rows_to_show):
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c == 3:
                    if val == "ACCEPT":
                        item.setForeground(Qt.GlobalColor.green)
                    elif val == "CONDITIONAL":
                        item.setForeground(Qt.GlobalColor.yellow)
                    elif val in ("REJECT", "FAILED"):
                        item.setForeground(Qt.GlobalColor.red)
                self.fb_table.setItem(r, c, item)

    # ------------------------------------------------------------------
    # Exports
    # ------------------------------------------------------------------
    def _on_export_csv(self) -> None:
        if self._current_sim is None or self._current_df.empty:
            QMessageBox.information(self, "Nothing to Export", "Select a simulation with data first.")
            return
        default_path = self.settings.data_dir / "exports" / f"evaluations_sim{self._current_sim['id']}.csv"
        default_path.parent.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", str(default_path), "CSV Files (*.csv)")
        if not path:
            return
        try:
            export_csv(self._current_df, Path(path))
            QMessageBox.information(self, "CSV Exported", f"Saved evaluations CSV to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", str(exc))

    def _on_export_md(self) -> None:
        if self._current_sim is None or self._current_product is None:
            QMessageBox.information(self, "Nothing to Export", "Select a simulation first.")
            return
        default_path = self.settings.data_dir / "exports" / f"report_sim{self._current_sim['id']}.md"
        default_path.parent.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Markdown Report", str(default_path), "Markdown Files (*.md)"
        )
        if not path:
            return
        try:
            text = build_report(
                product=self._current_product,
                simulation=self._current_sim,
                df=self._current_df,
                segments=self._current_segments,
                mode=self._current_sim["provider"],
            )
            Path(path).write_text(text, encoding="utf-8")
            QMessageBox.information(self, "Report Exported", f"Saved Markdown report to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", str(exc))

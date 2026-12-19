from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from .. import analytics
from . import theme
from ..engine import parse_price_list
from ..models import ProviderMode, Simulation, SimulationStatus
from ..providers import ProviderError, create_provider
from .pages_overview import BUSY_MESSAGE, BasePage
from .widgets import (
    BarChart,
    StatCard,
    confirm,
    fill_table,
    make_table,
    page_header,
    pct,
    row_id,
    section_label,
    set_combo,
    show_error,
    show_info,
    subtle_label,
    tag_row_ids,
)
from .workers import BackgroundTask


def py_value(value: Any) -> Any:
    """Convert pandas/numpy scalars to plain Python, mapping NaN/NA to None."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value.item() if hasattr(value, "item") else value


def fill_frame(table: QTableWidget, frame: pd.DataFrame,
               verdict_column: Optional[str] = None) -> None:
    """Show a DataFrame in a table, optionally colouring a verdict column."""
    table.setColumnCount(len(frame.columns))
    table.setHorizontalHeaderLabels([str(c) for c in frame.columns])
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeToContents)
    header.setStretchLastSection(True)
    rows = [[py_value(v) for v in record] for record in frame.itertuples(index=False, name=None)]
    colours = {}
    if verdict_column and verdict_column in frame.columns:
        col = list(frame.columns).index(verdict_column)
        for r, row in enumerate(rows):
            if row[col] in theme.VERDICT_COLORS:
                colours[(r, col)] = theme.VERDICT_COLORS[row[col]]
    fill_table(table, rows, colours)


def _or(value: Any, default: str) -> Any:
    return default if value is None else value


def load_frame(ctx, sim: Simulation, cache: dict) -> pd.DataFrame:
    if sim.population_id not in cache:
        cache[sim.population_id] = ctx.db.get_customers(sim.population_id)
    return analytics.evaluations_frame(ctx.db.get_evaluations(sim.id), cache[sim.population_id])


def _short_group(label: str) -> str:
    """Compact a group name for chart axis labels, e.g. 'High income · Price-tolerant' -> 'High · Tolerant'."""
    replacements = {" income": "", "Price-sensitive": "Sensitive", "Price-tolerant": "Tolerant",
                    "Value-balanced": "Balanced"}
    for old, new in replacements.items():
        label = label.replace(old, new)
    return label.replace(" · ", " · ").strip()


def sim_label(sim: Simulation) -> str:
    return f"{sim.name} · {sim.status.value} · {sim.created_at[:16].replace('T', ' ')}"


# --------------------------------------------------------------------------- New simulation
class NewSimulationPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._task: Optional[BackgroundTask] = None
        self._last_sim_id: Optional[str] = None
        self._priced_product_id: Optional[str] = None
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)
        root.addLayout(page_header(
            "New simulation",
            "Ask every synthetic customer in a population whether they would buy a product at a given price.",
        ))

        panel = QFrame()
        panel.setObjectName("panel")
        form_box = QVBoxLayout(panel)
        form_box.setContentsMargins(18, 16, 18, 16)
        form = QFormLayout()
        self.product = QComboBox()
        self.product.currentIndexChanged.connect(self._on_product_changed)
        self.population = QComboBox()
        self.provider = QComboBox()
        for mode in ProviderMode:
            self.provider.addItem(mode.value.capitalize(), mode.value)
        self.price = QDoubleSpinBox()
        self.price.setRange(0.01, 1_000_000_000)
        self.price.setDecimals(2)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Optional, defaults to product name and price")
        form.addRow("Product", self.product)
        form.addRow("Population", self.population)
        form.addRow("Price for this run", self.price)
        form.addRow("Provider", self.provider)
        form.addRow("Simulation name", self.name)
        form_box.addLayout(form)
        self.hint = subtle_label("")
        form_box.addWidget(self.hint)
        root.addWidget(panel)

        buttons = QHBoxLayout()
        self.run_btn = QPushButton("Run simulation")
        self.run_btn.setObjectName("primary")
        self.run_btn.clicked.connect(self._run)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel)
        self.open_btn = QPushButton("Open results")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(lambda: self._last_sim_id and self.open_simulation.emit(self._last_sim_id))
        buttons.addWidget(self.run_btn)
        buttons.addWidget(self.cancel_btn)
        buttons.addStretch(1)
        buttons.addWidget(self.open_btn)
        root.addLayout(buttons)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setFormat("%v / %m customers")
        root.addWidget(self.progress)

        root.addWidget(section_label("Activity"))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        root.addWidget(self.log, 1)

    def refresh(self) -> None:
        products = self.ctx.db.list_products()
        pops = self.ctx.db.list_populations()
        set_combo(self.product, [(p.name, p.id) for p in products], keep=self.product.currentData())
        set_combo(self.population, [(f"{p.name} · {p.size} customers", p.id) for p in pops],
                  keep=self.population.currentData())
        if self.provider.currentIndex() < 0 or not self.provider.currentData():
            idx = self.provider.findData(self.ctx.settings.default_provider)
            self.provider.setCurrentIndex(max(0, idx))
        if not products or not pops:
            self.hint.setText("Create at least one product and one population to run a simulation.")
        else:
            self.hint.setText(self._provider_hint())
        if self.product.currentData() != self._priced_product_id:
            self._on_product_changed()
        self.run_btn.setEnabled(self._task is None and not self.is_busy() and bool(products) and bool(pops))

    def _provider_hint(self) -> str:
        from ..config import resolve_api_key
        mode = self.provider.currentData()
        has_key = bool(resolve_api_key(self.ctx.settings))
        if mode == "gemini" and not has_key:
            return "Gemini is selected but no API key is configured. Add one in Settings."
        if mode == "auto":
            return "Auto uses Gemini when a key is configured, otherwise the offline Mock provider."
        if mode == "mock":
            return "Mock is a local heuristic model. It works offline and is deterministic."
        return "Gemini sends one request per customer, so large populations use API quota."

    def _on_product_changed(self) -> None:
        product_id = self.product.currentData()
        product = self.ctx.db.get_product(product_id) if product_id else None
        if product:
            self.price.setValue(product.price)
            self._priced_product_id = product.id

    def _run(self) -> None:
        if self.is_busy():
            show_info(self, BUSY_MESSAGE)
            return
        product_id = self.product.currentData()
        population_id = self.population.currentData()
        product = self.ctx.db.get_product(product_id) if product_id else None
        if product is None or population_id is None:
            show_error(self, "Choose a product and a population first.")
            return
        try:
            provider = create_provider(self.provider.currentData(), self.ctx.settings)
            run_product = product.with_price(self.price.value())
        except (ProviderError, ValueError) as exc:
            show_error(self, str(exc))
            return
        name = self.name.text().strip() or None
        total = len(self.ctx.db.get_customers(population_id))
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(0)
        self._log(f"Starting '{name or run_product.name}' at {run_product.price:.2f} with {provider.name} "
                  f"over {total} customers.")

        def work(progress, cancel):
            return self.ctx.service.run_simulation(
                run_product, population_id, provider, name=name, progress=progress, cancel=cancel
            )

        task = BackgroundTask(work)
        task.progress.connect(self._on_progress)
        task.succeeded.connect(self._on_done)
        task.failed.connect(self._on_failed)
        self._task = task
        self._set_running(True)
        self._start_task(task)

    def _set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running)
        self.cancel_btn.setEnabled(running)
        self.product.setEnabled(not running)
        self.population.setEnabled(not running)
        self.price.setEnabled(not running)

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)

    def _on_done(self, sim: Simulation) -> None:
        self._task = None
        self._set_running(False)
        self._last_sim_id = sim.id
        self.open_btn.setEnabled(True)
        self._log(
            f"Finished: {sim.status.value}. Succeeded {sim.succeeded}, failed {sim.failed}. {sim.message}".rstrip()
        )
        self.window().statusBar().showMessage("Simulation finished.", 5000)

    def _on_failed(self, message: str) -> None:
        self._task = None
        self._set_running(False)
        self._log(f"Error: {message}")
        show_error(self, f"The simulation could not complete:\n{message}")

    def _cancel(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._log("Cancelling… results already received are kept.")

    def _log(self, text: str) -> None:
        self.log.appendPlainText(text)


# --------------------------------------------------------------------------- Results
class ResultsPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._frame = analytics.evaluations_frame([], [])
        self._sim: Optional[Simulation] = None
        self._cache: dict = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)
        root.addLayout(page_header("Simulation results", "Verdicts, purchase interest and reasons per customer."))

        top = QHBoxLayout()
        self.selector = QComboBox()
        self.selector.setMinimumWidth(380)
        self.selector.currentIndexChanged.connect(self._on_selected)
        self.export_btn = QPushButton("Export CSV")
        self.export_btn.clicked.connect(self._export)
        top.addWidget(QLabel("Simulation"))
        top.addWidget(self.selector, 1)
        top.addWidget(self.export_btn)
        root.addLayout(top)

        self.status = subtle_label("")
        root.addWidget(self.status)

        grid = QHBoxLayout()
        grid.setSpacing(10)
        self.cards = {
            key: StatCard(label)
            for key, label in [
                ("total", "Customers"), ("evaluated", "Evaluated"), ("failed", "Failed"),
                ("accept", "Accept"), ("conditional", "Conditional"), ("reject", "Reject"),
                ("avg", "Avg interest"), ("median", "Median interest"),
            ]
        }
        for card in self.cards.values():
            grid.addWidget(card)
        root.addLayout(grid)

        charts = QHBoxLayout()
        charts.setSpacing(12)
        self.verdict_chart = BarChart(height=170)
        self.interest_chart = BarChart(height=170)
        charts.addWidget(self._panel("Verdicts", self.verdict_chart))
        charts.addWidget(self._panel("Purchase interest distribution", self.interest_chart))
        root.addLayout(charts)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.table = make_table([])
        self.table.itemSelectionChanged.connect(self._on_row)
        body.addWidget(self.table, 3)
        side = QFrame()
        side.setObjectName("panel")
        side_box = QVBoxLayout(side)
        side_box.setContentsMargins(14, 12, 14, 12)
        side_box.addWidget(section_label("Customer feedback"))
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("Select a customer to read the AI's reasoning.")
        side_box.addWidget(self.detail, 1)
        side_box.addWidget(section_label("Top concerns"))
        self.concerns = subtle_label("")
        side_box.addWidget(self.concerns)
        body.addWidget(side, 2)
        root.addLayout(body, 1)

    @staticmethod
    def _panel(title: str, widget: QWidget) -> QFrame:
        frame = QFrame()
        frame.setObjectName("panel")
        box = QVBoxLayout(frame)
        box.setContentsMargins(12, 10, 12, 10)
        box.addWidget(section_label(title))
        box.addWidget(widget)
        return frame

    def refresh(self) -> None:
        self._cache = {}
        current = self.selector.currentData()
        sims = self.ctx.db.list_simulations()
        set_combo(self.selector, [(sim_label(s), s.id) for s in sims], keep=current)
        if not sims:
            self._clear()
            return
        self._load(self.selector.currentData() or sims[0].id)

    def select_simulation(self, sim_id: str) -> None:
        idx = self.selector.findData(sim_id)
        if idx < 0:
            self.refresh()
            idx = self.selector.findData(sim_id)
        if idx >= 0:
            self.selector.setCurrentIndex(idx)

    def _on_selected(self, _index: int) -> None:
        sim_id = self.selector.currentData()
        if sim_id:
            self._load(sim_id)

    def _clear(self) -> None:
        self._sim = None
        for card in self.cards.values():
            card.set_value("–")
        self.table.setRowCount(0)
        self.status.setText("No simulations yet. Run one from New Simulation.")
        self.verdict_chart.set_data([])
        self.interest_chart.set_data([])
        self.concerns.setText("")

    def _load(self, sim_id: str) -> None:
        sim = self.ctx.db.get_simulation(sim_id)
        if sim is None:
            self._clear()
            return
        self._sim = sim
        frame = load_frame(self.ctx, sim, self._cache)
        self._frame = frame
        s = analytics.summarize(sim, frame)

        self.cards["total"].set_value(f"{s['total']:,}")
        self.cards["evaluated"].set_value(f"{s['evaluated']:,}")
        self.cards["failed"].set_value(f"{s['failed']:,}")
        self.cards["accept"].set_value(pct(s["accept_rate"]))
        self.cards["conditional"].set_value(pct(s["conditional_rate"]))
        self.cards["reject"].set_value(pct(s["reject_rate"]))
        self.cards["avg"].set_value("–" if s["avg_interest"] is None else f"{s['avg_interest']:.1f}")
        self.cards["median"].set_value("–" if s["median_interest"] is None else f"{s['median_interest']:.0f}")

        counts = analytics.verdict_counts(frame)
        self.verdict_chart.set_data([(v.title(), counts[v], theme.VERDICT_COLORS[v]) for v in analytics.VERDICTS])
        hist = analytics.interest_histogram(frame)
        self.interest_chart.set_data([(label, n, theme.ACCENT) for label, n in hist])

        self.status.setText(
            f"{sim.name} · price {sim.product_price:,.2f} · provider {sim.provider} · status {sim.status.value}"
            + (f". {sim.message}" if sim.message else "")
        )
        self.concerns.setText(
            "\n".join(f"• {c} ({n})" for c, n in s["top_concerns"]) or "No concerns recorded."
        )
        view = frame[["customer", "age", "income", "budget", "price_sensitivity", "verdict",
                      "purchase_interest", "main_concern", "status"]].copy()
        view["budget"] = view["budget"].round(2)
        view["price_sensitivity"] = view["price_sensitivity"].round(2)
        view = view.rename(columns={
            "customer": "Customer", "age": "Age", "income": "Income", "budget": "Budget",
            "price_sensitivity": "Price sens.", "verdict": "Verdict", "purchase_interest": "Interest",
            "main_concern": "Main concern", "status": "Status",
        })
        fill_frame(self.table, view, verdict_column="Verdict")
        self.detail.clear()

    def _on_row(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows or self._frame.empty:
            return
        record = self._frame.iloc[rows[0].row()]
        lines = [
            f"{record['customer']} ({record['occupation']}, {record['income']} income)",
            f"Verdict: {_or(py_value(record['verdict']), 'n/a')}   "
            f"Interest: {_or(py_value(record['purchase_interest']), 'n/a')}",
            "",
            f"Reason: {py_value(record['reason']) or '—'}",
            f"Main concern: {py_value(record['main_concern']) or '—'}",
            f"Suggestion: {py_value(record['suggestion']) or '—'}",
            "",
            f"In their words: {py_value(record['feedback']) or '—'}",
        ]
        if py_value(record["error"]):
            lines += ["", f"Evaluation error: {record['error']}"]
        self.detail.setPlainText("\n".join(lines))

    def _export(self) -> None:
        if self._sim is None or self._frame.empty:
            show_info(self, "There are no results to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export results", f"{self._sim.name}.csv", "CSV files (*.csv)")
        if path:
            target = analytics.export_frame(self._frame, path)
            self.window().statusBar().showMessage(f"Exported {len(self._frame)} rows to {target}", 6000)


# --------------------------------------------------------------------------- Segmentation
class SegmentationPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._cache: dict = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)
        root.addLayout(page_header(
            "Customer segmentation",
            "How acceptance differs across customer groups. Segments combine income level and price sensitivity.",
        ))

        top = QHBoxLayout()
        self.selector = QComboBox()
        self.selector.setMinimumWidth(380)
        self.selector.currentIndexChanged.connect(lambda _i: self._load())
        self.group = QComboBox()
        for label in analytics.BREAKDOWN_FIELDS:
            self.group.addItem(label, analytics.BREAKDOWN_FIELDS[label])
        self.group.currentIndexChanged.connect(lambda _i: self._load())
        top.addWidget(QLabel("Simulation"))
        top.addWidget(self.selector, 1)
        top.addWidget(QLabel("Group by"))
        top.addWidget(self.group)
        root.addLayout(top)

        self.chart = BarChart(height=200)
        chart_panel = QFrame()
        chart_panel.setObjectName("panel")
        cb = QVBoxLayout(chart_panel)
        cb.setContentsMargins(12, 10, 12, 10)
        cb.addWidget(section_label("Accept rate by group (%)"))
        cb.addWidget(self.chart)
        root.addWidget(chart_panel)

        self.table = make_table([])
        root.addWidget(self.table, 1)
        self.note = subtle_label("")
        root.addWidget(self.note)

    def refresh(self) -> None:
        self._cache = {}
        current = self.selector.currentData()
        sims = [s for s in self.ctx.db.list_simulations()]
        set_combo(self.selector, [(sim_label(s), s.id) for s in sims], keep=current)
        self._load()

    def _load(self) -> None:
        sim_id = self.selector.currentData()
        sim = self.ctx.db.get_simulation(sim_id) if sim_id else None
        if sim is None:
            self.table.setRowCount(0)
            self.chart.set_data([])
            self.note.setText("Run a simulation to see how customer groups respond.")
            return
        frame = load_frame(self.ctx, sim, self._cache)
        by = self.group.currentData()
        table = analytics.breakdown(frame, by)
        fill_frame(self.table, table)
        if table.empty:
            self.chart.set_data([])
            self.note.setText("No successful evaluations to segment.")
        else:
            self.chart.set_data([(_short_group(str(r[table.columns[0]])), float(r["Accept %"]), theme.ACCENT)
                                 for _, r in table.iterrows()], suffix="%")
            self.note.setText(
                "Segment = income level · price sensitivity (Price-sensitive ≥ 0.66, Price-tolerant ≤ 0.33). "
                "Small groups produce noisy rates."
            )


# --------------------------------------------------------------------------- Price experiments
class ExperimentsPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._task: Optional[BackgroundTask] = None
        self._cache: dict = {}
        root = QHBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.addLayout(page_header(
            "Price experiments",
            "Test several prices on the same population so the only difference between runs is the price.",
        ))
        panel = QFrame()
        panel.setObjectName("panel")
        pb = QVBoxLayout(panel)
        pb.setContentsMargins(16, 14, 16, 14)
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g. Lamp price test")
        self.product = QComboBox()
        self.population = QComboBox()
        self.provider = QComboBox()
        for mode in ProviderMode:
            self.provider.addItem(mode.value.capitalize(), mode.value)
        self.prices = QLineEdit("10, 15, 20, 25, 30")
        self.prices.setToolTip("Comma-separated prices. Up to 25 distinct values.")
        form.addRow("Experiment name", self.name)
        form.addRow("Product", self.product)
        form.addRow("Population", self.population)
        form.addRow("Provider", self.provider)
        form.addRow("Prices to test", self.prices)
        pb.addLayout(form)
        btns = QHBoxLayout()
        self.run_btn = QPushButton("Run experiment")
        self.run_btn.setObjectName("primary")
        self.run_btn.clicked.connect(self._run)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel)
        btns.addWidget(self.run_btn)
        btns.addWidget(self.cancel_btn)
        btns.addStretch(1)
        pb.addLayout(btns)
        self.progress = QProgressBar()
        self.progress.setFormat("%v / %m evaluations")
        self.progress.setValue(0)
        pb.addWidget(self.progress)
        self.run_note = subtle_label("")
        pb.addWidget(self.run_note)
        left.addWidget(panel)
        left.addStretch(1)
        root.addLayout(left, 2)

        right = QVBoxLayout()
        top = QHBoxLayout()
        self.selector = QComboBox()
        self.selector.currentIndexChanged.connect(lambda _i: self._load())
        top.addWidget(QLabel("Experiment"))
        top.addWidget(self.selector, 1)
        right.addLayout(top)
        self.best = QLabel("")
        self.best.setObjectName("sectionTitle")
        right.addWidget(self.best)
        self.chart = BarChart(height=170)
        right.addWidget(self.chart)
        self.table = make_table([])
        right.addWidget(self.table, 1)
        right.addWidget(subtle_label(
            "Revenue index = price × acceptance rate. It is a rough heuristic for comparing price points, "
            "not a revenue forecast. It ignores cost, volume limits and how the AI model may be biased."
        ))
        root.addLayout(right, 3)

    def refresh(self) -> None:
        self._cache = {}
        products = self.ctx.db.list_products()
        pops = self.ctx.db.list_populations()
        set_combo(self.product, [(p.name, p.id) for p in products], keep=self.product.currentData())
        set_combo(self.population, [(f"{p.name} · {p.size} customers", p.id) for p in pops],
                  keep=self.population.currentData())
        if self.provider.currentIndex() < 0 or not self.provider.currentData():
            self.provider.setCurrentIndex(max(0, self.provider.findData(self.ctx.settings.default_provider)))
        self.run_btn.setEnabled(self._task is None and not self.is_busy() and bool(products) and bool(pops))
        if not products or not pops:
            self.run_note.setText("Create a product and a population first.")
        experiments = self.ctx.db.list_experiments()
        current = self.selector.currentData()
        set_combo(self.selector, [(f"{e.name} · {len(e.prices)} prices · {e.created_at[:10]}", e.id)
                                  for e in experiments], keep=current)
        self._load()

    def _load(self) -> None:
        exp_id = self.selector.currentData()
        exp = self.ctx.db.get_experiment(exp_id) if exp_id else None
        if exp is None:
            self.table.setRowCount(0)
            self.chart.set_data([])
            self.best.setText("No experiments yet.")
            return
        pairs = [(s, load_frame(self.ctx, s, self._cache)) for s in self.ctx.db.list_experiment_simulations(exp.id)]
        table = analytics.price_experiment_table(pairs)
        fill_frame(self.table, table)
        self.chart.set_data([(f"{r['Price']:g}", float(r["Accept %"]), theme.ACCENT) for _, r in table.iterrows()],
                            suffix="%")
        best = analytics.best_price(table)
        self.best.setText(
            f"Highest revenue index at {best:,.2f}" if best is not None else "No successful evaluations yet."
        )

    def _run(self) -> None:
        if self.is_busy():
            show_info(self, BUSY_MESSAGE)
            return
        try:
            prices = parse_price_list(self.prices.text())
        except ValueError as exc:
            show_error(self, str(exc))
            return
        product = self.ctx.db.get_product(self.product.currentData() or "")
        population_id = self.population.currentData()
        if product is None or population_id is None:
            show_error(self, "Choose a product and a population first.")
            return
        try:
            provider = create_provider(self.provider.currentData(), self.ctx.settings)
        except ProviderError as exc:
            show_error(self, str(exc))
            return
        name = self.name.text().strip() or f"{product.name} price test"
        customers = len(self.ctx.db.get_customers(population_id))
        total = len(prices) * customers
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(0)
        self.run_note.setText(f"Testing {len(prices)} prices on {customers} customers…")

        def work(progress, cancel):
            return self.ctx.service.run_price_experiment(
                name, product, population_id, prices, provider, progress=progress, cancel=cancel
            )

        task = BackgroundTask(work)
        task.progress.connect(lambda d, t: (self.progress.setRange(0, max(1, t)), self.progress.setValue(d)))
        task.succeeded.connect(self._on_done)
        task.failed.connect(self._on_failed)
        self._task = task
        self._set_running(True)
        self._start_task(task)

    def _set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running)
        self.cancel_btn.setEnabled(running)

    def _on_done(self, exp) -> None:
        self._task = None
        self._set_running(False)
        self.run_note.setText(f"Experiment “{exp.name}” finished.")
        self.refresh()
        idx = self.selector.findData(exp.id)
        if idx >= 0:
            self.selector.setCurrentIndex(idx)

    def _on_failed(self, message: str) -> None:
        self._task = None
        self._set_running(False)
        self.run_note.setText("Experiment stopped with an error.")
        show_error(self, f"The experiment could not complete:\n{message}")

    def _cancel(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self.run_note.setText("Cancelling after the current requests finish…")


# --------------------------------------------------------------------------- History
class HistoryPage(BasePage):
    STATUSES = ["All", *[s.value for s in SimulationStatus]]

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._ids: list[str] = []
        self._all: list[Simulation] = []
        self._summaries: dict = {}
        self._cache: dict = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(12)
        root.addLayout(page_header("Simulation history", "Every simulation and experiment run, stored in the database."))

        top = QHBoxLayout()
        self.filter = QComboBox()
        for status in self.STATUSES:
            self.filter.addItem(status.capitalize(), status)
        self.filter.currentIndexChanged.connect(lambda _i: self._fill())
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        top.addWidget(QLabel("Status"))
        top.addWidget(self.filter)
        top.addStretch(1)
        top.addWidget(refresh)
        root.addLayout(top)

        self.table = make_table([])
        self.table.doubleClicked.connect(self._open_selected)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        open_btn = QPushButton("Open results")
        open_btn.clicked.connect(self._open_selected)
        delete_btn = QPushButton("Delete selected")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self._delete_selected)
        export_btn = QPushButton("Export history CSV")
        export_btn.clicked.connect(self._export)
        actions.addWidget(open_btn)
        actions.addWidget(delete_btn)
        actions.addStretch(1)
        actions.addWidget(export_btn)
        root.addLayout(actions)
        self._frame = pd.DataFrame()

    def refresh(self) -> None:
        self._cache = {}
        self._all = self.ctx.db.list_simulations()
        self._summaries = {}
        for sim in self._all:
            frame = load_frame(self.ctx, sim, self._cache)
            self._summaries[sim.id] = analytics.summarize(sim, frame)
        self._fill()

    def _visible(self):
        status = self.filter.currentData()
        return [s for s in self._all if status == "All" or s.status.value == status]

    def _fill(self) -> None:
        sims = self._visible()
        self._ids = [s.id for s in sims]
        self._frame = analytics.history_frame(sims, self._summaries)
        if self._frame.empty:
            self.table.setColumnCount(0)
            self.table.setRowCount(0)
            return
        fill_frame(self.table, self._frame.drop(columns=["Simulation ID"]))
        tag_row_ids(self.table, self._ids)

    def _selected_id(self) -> Optional[str]:
        rows = self.table.selectionModel().selectedRows()
        return row_id(self.table, rows[0].row()) if rows else None

    def _open_selected(self, *_args) -> None:
        sim_id = self._selected_id()
        if sim_id:
            self.open_simulation.emit(sim_id)
        else:
            show_info(self, "Select a simulation first.")

    def _delete_selected(self) -> None:
        if self.is_busy():
            show_info(self, BUSY_MESSAGE)
            return
        sim_id = self._selected_id()
        if not sim_id:
            show_info(self, "Select a simulation to delete.")
            return
        if confirm(self, "Delete this simulation and all of its evaluations? This cannot be undone."):
            self.ctx.db.delete_simulation(sim_id)
            self.refresh()

    def _export(self) -> None:
        if self._frame.empty:
            show_info(self, "No simulations to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export history", "simulation_history.csv", "CSV files (*.csv)")
        if path:
            target = analytics.export_frame(self._frame, path)
            self.window().statusBar().showMessage(f"Exported history to {target}", 6000)

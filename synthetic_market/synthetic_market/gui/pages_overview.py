from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from pydantic import ValidationError

from ..config import DEFAULT_GEMINI_MODEL, api_key_source, data_dir, mask_key, resolve_api_key
from ..models import Product, ProviderMode, new_id, utc_now
from ..providers import check_gemini_connection
from ..services import AppContext
from .widgets import (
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
    validation_message,
)
from .workers import BackgroundTask


BUSY_MESSAGE = "Another job is still running. Wait for it to finish or cancel it first."


class BasePage(QWidget):
    open_simulation = Signal(str)

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx

    def refresh(self) -> None:  # overridden by pages
        pass

    def is_busy(self) -> bool:
        return self.ctx.is_busy()

    def _start_task(self, task: BackgroundTask) -> None:
        self.ctx.active_tasks.append(task)
        task.finished.connect(lambda t=task: self._forget_task(t))
        task.start()

    def _forget_task(self, task: BackgroundTask) -> None:
        if task in self.ctx.active_tasks:
            self.ctx.active_tasks.remove(task)


# --------------------------------------------------------------------------- Dashboard
class DashboardPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        layout.addLayout(page_header("Dashboard", "Overview of your products, customers and simulations."))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = {
            key: StatCard(label)
            for key, label in [
                ("products", "Products"),
                ("customers", "Synthetic customers"),
                ("simulations", "Simulations run"),
                ("evaluations", "Evaluations completed"),
                ("acceptance_rate", "Overall acceptance"),
                ("provider", "AI provider"),
            ]
        }
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 3, i % 3)
        layout.addLayout(grid)

        layout.addWidget(section_label("Recent simulations"))
        self.table = make_table(["Created", "Simulation", "Product", "Price", "Status", "Succeeded", "Failed"])
        self.table.doubleClicked.connect(lambda idx: self._open(idx.row()))
        layout.addWidget(self.table, 1)
        self._ids: list[str] = []

        footer = QHBoxLayout()
        footer.addWidget(subtle_label("Double-click a simulation to open its results."))
        footer.addStretch(1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        footer.addWidget(refresh)
        layout.addLayout(footer)

    def refresh(self) -> None:
        stats = self.ctx.db.overall_stats()
        for key in ("products", "customers", "simulations", "evaluations"):
            self.cards[key].set_value(f"{stats[key]:,}")
        self.cards["acceptance_rate"].set_value(pct(stats["acceptance_rate"]))
        key = resolve_api_key(self.ctx.settings)
        self.cards["provider"].set_value("Gemini" if key else "Mock")

        sims = self.ctx.db.list_simulations(limit=15)
        rows = [
            (s.created_at[:16].replace("T", " "), s.name, s.product_name, s.product_price, s.status.value,
             s.succeeded, s.failed)
            for s in sims
        ]
        fill_table(self.table, rows)
        self._ids = [s.id for s in sims]
        tag_row_ids(self.table, self._ids)

    def _open(self, row: int) -> None:
        if 0 <= row < len(self._ids):
            self.open_simulation.emit(self._ids[row])


# --------------------------------------------------------------------------- Products
class ProductsPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._current_id: Optional[str] = None
        root = QHBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.addLayout(page_header("Products", "Define the products you want to test on synthetic customers."))
        self.table = make_table(["Name", "Category", "Price", "Quality", "Features"])
        self.table.itemSelectionChanged.connect(self._on_select)
        left.addWidget(self.table, 1)
        root.addLayout(left, 3)

        panel = QFrame()
        panel.setObjectName("panel")
        form_layout = QVBoxLayout(panel)
        form_layout.setContentsMargins(18, 16, 18, 16)
        form_layout.addWidget(section_label("Product details"))
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g. Reusable steel water bottle")
        self.category = QLineEdit("General")
        self.description = QPlainTextEdit()
        self.description.setPlaceholderText("What it is, who it is for, what makes it different.")
        self.description.setFixedHeight(90)
        self.price = QDoubleSpinBox()
        self.price.setRange(0.01, 1_000_000_000)
        self.price.setDecimals(2)
        self.price.setValue(19.99)
        self.quality = QSpinBox()
        self.quality.setRange(0, 100)
        self.quality.setValue(50)
        self.features = QPlainTextEdit()
        self.features.setPlaceholderText("One feature per line")
        self.features.setFixedHeight(90)
        form.addRow("Name", self.name)
        form.addRow("Category", self.category)
        form.addRow("Description", self.description)
        form.addRow("Price", self.price)
        form.addRow("Quality (0-100)", self.quality)
        form.addRow("Features", self.features)
        form_layout.addLayout(form)

        buttons = QHBoxLayout()
        new_btn = QPushButton("New product")
        new_btn.clicked.connect(self._clear_form)
        save_btn = QPushButton("Save product")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._save)
        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self._delete)
        buttons.addWidget(new_btn)
        buttons.addStretch(1)
        buttons.addWidget(delete_btn)
        buttons.addWidget(save_btn)
        form_layout.addLayout(buttons)
        form_layout.addWidget(subtle_label(
            "Deleting a product keeps the results of simulations already run with it."))
        form_layout.addStretch(1)
        root.addWidget(panel, 2)

    def refresh(self) -> None:
        products = self.ctx.db.list_products()
        rows = [(p.name, p.category, p.price, p.quality, len(p.features)) for p in products]
        fill_table(self.table, rows)
        tag_row_ids(self.table, [p.id for p in products])
        if self._current_id and not any(p.id == self._current_id for p in products):
            self._clear_form()

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        product_id = row_id(self.table, rows[0].row())
        product = self.ctx.db.get_product(product_id) if product_id else None
        if product:
            self._load(product)

    def _load(self, product: Product) -> None:
        self._current_id = product.id
        self.name.setText(product.name)
        self.category.setText(product.category)
        self.description.setPlainText(product.description)
        self.price.setValue(product.price)
        self.quality.setValue(product.quality)
        self.features.setPlainText("\n".join(product.features))

    def _clear_form(self) -> None:
        self._current_id = None
        self.table.clearSelection()
        self.name.clear()
        self.category.setText("General")
        self.description.clear()
        self.price.setValue(19.99)
        self.quality.setValue(50)
        self.features.clear()

    def _save(self) -> None:
        existing = self.ctx.db.get_product(self._current_id) if self._current_id else None
        try:
            product = Product(
                id=self._current_id or new_id(),
                name=self.name.text(),
                category=self.category.text() or "General",
                description=self.description.toPlainText(),
                price=self.price.value(),
                quality=self.quality.value(),
                features=self.features.toPlainText(),
                created_at=existing.created_at if existing else utc_now(),
            )
        except ValidationError as exc:
            show_error(self, validation_message(exc))
            return
        self.ctx.db.save_product(product)
        self._current_id = product.id
        self.refresh()
        self._select(product.id)
        self.window().statusBar().showMessage(f"Saved product “{product.name}”.", 4000)

    def _select(self, product_id: str) -> None:
        for r in range(self.table.rowCount()):
            if row_id(self.table, r) == product_id:
                self.table.selectRow(r)
                break

    def _delete(self) -> None:
        if not self._current_id:
            show_info(self, "Select a product to delete.")
            return
        if confirm(self, "Delete this product? Past simulation results will be kept."):
            self.ctx.db.delete_product(self._current_id)
            self._clear_form()
            self.refresh()


# --------------------------------------------------------------------------- Customers
class CustomersPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(12)
        root.addLayout(page_header(
            "Customers",
            "Synthetic customer populations. The same seed always generates the same customers.",
        ))

        top = QHBoxLayout()
        self.population = QComboBox()
        self.population.currentIndexChanged.connect(lambda _i: self._show_population())
        top.addWidget(QLabel("Population"))
        top.addWidget(self.population, 1)
        root.addLayout(top)

        self.info = subtle_label("")
        root.addWidget(self.info)

        self._customers: dict = {}
        self.table = make_table([
            "#", "Name", "Age", "Occupation", "Income", "Budget", "Price sensitivity",
            "Quality priority", "Segment", "Personality", "Preferences",
        ])
        self.table.itemSelectionChanged.connect(self._show_detail)
        root.addWidget(self.table, 1)
        self.detail = subtle_label("Select a customer to see their full profile.")
        root.addWidget(self.detail)

        gen = QFrame()
        gen.setObjectName("panel")
        gl = QHBoxLayout(gen)
        gl.setContentsMargins(16, 12, 16, 12)
        self.gen_name = QLineEdit("Population")
        self.gen_size = QSpinBox()
        self.gen_size.setRange(1, 5000)
        self.gen_size.setValue(200)
        self.gen_seed = QSpinBox()
        self.gen_seed.setRange(0, 2**31 - 1)
        self.gen_seed.setValue(42)
        gen_btn = QPushButton("Generate population")
        gen_btn.setObjectName("primary")
        gen_btn.clicked.connect(self._generate)
        gl.addWidget(QLabel("Name"))
        gl.addWidget(self.gen_name, 2)
        gl.addWidget(QLabel("Size"))
        gl.addWidget(self.gen_size)
        gl.addWidget(QLabel("Seed"))
        gl.addWidget(self.gen_seed)
        gl.addWidget(gen_btn)
        root.addWidget(gen)

    def refresh(self) -> None:
        current = self.population.currentData()
        pops = self.ctx.db.list_populations()
        set_combo(self.population, [(f"{p.name} · {p.size} customers · seed {p.seed}", p.id) for p in pops],
                  keep=current)
        self._show_population()

    def _show_population(self) -> None:
        pop_id = self.population.currentData()
        if not pop_id:
            self.table.setRowCount(0)
            self.info.setText("No populations yet. Generate one below.")
            return
        pop = self.ctx.db.get_population(pop_id)
        customers = self.ctx.db.get_customers(pop_id)
        self.info.setText(f"Created {pop.created_at[:16].replace('T', ' ')} · {len(customers)} customers")
        rows = [
            (c.position + 1, c.name, c.age, c.occupation, c.income_level.value.title(), c.budget,
             c.price_sensitivity, c.quality_priority, c.segment(), c.personality, ", ".join(c.preferences))
            for c in customers
        ]
        fill_table(self.table, rows)
        tag_row_ids(self.table, [c.id for c in customers])
        self._customers = {c.id: c for c in customers}

    def _show_detail(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        customer = self._customers.get(row_id(self.table, rows[0].row()))
        if customer:
            self.detail.setText(
                f"{customer.name}, {customer.age}, {customer.occupation}. Income {customer.income_level.value}, "
                f"budget {customer.budget:,.2f}. Personality: {customer.personality}. "
                f"Preferences: {', '.join(customer.preferences)}."
            )

    def _generate(self) -> None:
        try:
            pop = self.ctx.service.create_population(
                self.gen_name.text().strip() or "Population", self.gen_size.value(), self.gen_seed.value()
            )
        except ValidationError as exc:
            show_error(self, validation_message(exc))
            return
        self.refresh()
        idx = self.population.findData(pop.id)
        if idx >= 0:
            self.population.setCurrentIndex(idx)
        self.window().statusBar().showMessage(f"Generated {pop.size} customers.", 4000)


# --------------------------------------------------------------------------- Settings
class SettingsPage(BasePage):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)
        root.addLayout(page_header("Settings", "Configure the AI provider and simulation behaviour."))

        key_panel = QFrame()
        key_panel.setObjectName("panel")
        kl = QVBoxLayout(key_panel)
        kl.setContentsMargins(18, 16, 18, 16)
        kl.addWidget(section_label("Google Gemini API key"))
        self.key_status = QLabel()
        kl.addWidget(self.key_status)
        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.Password)
        self.key_input.setPlaceholderText("Paste a new key to save it locally")
        kl.addWidget(self.key_input)
        key_buttons = QHBoxLayout()
        save_key = QPushButton("Save key")
        save_key.setObjectName("primary")
        save_key.clicked.connect(self._save_key)
        remove_key = QPushButton("Remove saved key")
        remove_key.setObjectName("danger")
        remove_key.clicked.connect(self._remove_key)
        key_buttons.addWidget(save_key)
        key_buttons.addWidget(remove_key)
        key_buttons.addStretch(1)
        kl.addLayout(key_buttons)
        kl.addWidget(subtle_label(
            "The key is never displayed in full or written to logs. An environment variable named "
            "GEMINI_API_KEY takes priority over the saved key. Without a key the offline Mock provider is used."
        ))
        root.addWidget(key_panel)

        cfg = QFrame()
        cfg.setObjectName("panel")
        cl = QFormLayout(cfg)
        cl.setContentsMargins(18, 16, 18, 16)
        self.model = QLineEdit(DEFAULT_GEMINI_MODEL)
        self.provider = QComboBox()
        for mode in ProviderMode:
            self.provider.addItem(mode.value.capitalize(), mode.value)
        self.workers = QSpinBox()
        self.workers.setRange(1, 16)
        self.retries = QSpinBox()
        self.retries.setRange(0, 5)
        self.timeout = QDoubleSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setSuffix(" s")
        cl.addRow("Gemini model", self.model)
        cl.addRow("Default provider", self.provider)
        cl.addRow("Concurrent requests", self.workers)
        cl.addRow("Retries per customer", self.retries)
        cl.addRow("Request timeout", self.timeout)
        root.addWidget(cfg)

        bottom = QHBoxLayout()
        self.test_btn = QPushButton("Test Gemini connection")
        self.test_btn.clicked.connect(self._test)
        save = QPushButton("Save settings")
        save.setObjectName("primary")
        save.clicked.connect(self._save_settings)
        bottom.addWidget(self.test_btn)
        bottom.addStretch(1)
        bottom.addWidget(save)
        root.addLayout(bottom)

        self.location = subtle_label("")
        root.addWidget(self.location)
        root.addStretch(1)

    def refresh(self) -> None:
        s = self.ctx.settings
        key = resolve_api_key(s)
        if key:
            self.key_status.setText(f"Key active ({api_key_source(s)}): {mask_key(key)}")
            self.key_status.setObjectName("success")
        else:
            self.key_status.setText("No key configured. Simulations use the offline Mock provider.")
            self.key_status.setObjectName("warning")
        self.key_status.setStyle(self.key_status.style())
        self.model.setText(s.gemini_model)
        idx = self.provider.findData(s.default_provider)
        self.provider.setCurrentIndex(max(0, idx))
        self.workers.setValue(s.max_workers)
        self.retries.setValue(s.max_retries)
        self.timeout.setValue(s.request_timeout)
        self.location.setText(f"Data folder: {data_dir()}")

    def _save_key(self) -> None:
        key = self.key_input.text().strip()
        if not key or any(ch.isspace() for ch in key):
            show_error(self, "Paste the API key exactly as issued (no spaces).")
            return
        self.ctx.settings.gemini_api_key = key
        self.ctx.save_settings()
        self.key_input.clear()
        self.refresh()
        show_info(self, "API key saved locally. It is not shown again.")

    def _remove_key(self) -> None:
        if confirm(self, "Remove the saved API key from this computer?"):
            self.ctx.settings.gemini_api_key = ""
            self.ctx.save_settings()
            self.refresh()

    def _save_settings(self) -> None:
        s = self.ctx.settings
        s.gemini_model = self.model.text().strip() or DEFAULT_GEMINI_MODEL
        s.default_provider = self.provider.currentData()
        s.max_workers = self.workers.value()
        s.max_retries = self.retries.value()
        s.request_timeout = self.timeout.value()
        self.ctx.save_settings()
        self.refresh()
        self.window().statusBar().showMessage("Settings saved.", 4000)

    def _test(self) -> None:
        if self.is_busy():
            show_info(self, BUSY_MESSAGE)
            return
        if not resolve_api_key(self.ctx.settings):
            show_error(self, "Add an API key first.")
            return
        self.test_btn.setEnabled(False)
        self.test_btn.setText("Testing…")
        settings = self.ctx.settings

        def work(_progress, _cancel):
            return check_gemini_connection(settings)

        task = BackgroundTask(work)
        task.succeeded.connect(self._test_ok)
        task.failed.connect(self._test_failed)
        self._start_task(task)

    def _test_done(self) -> None:
        self.test_btn.setEnabled(True)
        self.test_btn.setText("Test Gemini connection")

    def _test_ok(self, message: str) -> None:
        self._test_done()
        show_info(self, message, "Connection test")

    def _test_failed(self, message: str) -> None:
        self._test_done()
        show_error(self, f"Connection test failed: {message}", "Connection test")

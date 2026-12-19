from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from database.db import connect
from database.repository import Repository
from engine.customer_loader import load_population
from engine.population import generate_population
from gui.theme import COLORS
from gui.widgets.kpi_card import KpiCard
from gui.workers import SimulationWorker


class SimulationCenterPage(QWidget):
    simulation_completed = Signal(int)  # simulation_id

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._worker: SimulationWorker | None = None
        self._last_sim_id: int | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # Provider notice banner
        self.mode_banner = QFrame()
        self.mode_banner.setObjectName("MockBanner")
        bl = QVBoxLayout(self.mode_banner)
        bl.setContentsMargins(14, 10, 14, 10)
        self.mode_banner_label = QLabel()
        self.mode_banner_label.setWordWrap(True)
        self.mode_banner_label.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 12px;")
        bl.addWidget(self.mode_banner_label)
        root.addWidget(self.mode_banner)

        # Configuration card
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cl = QVBoxLayout(cfg_card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(12)

        title = QLabel("Simulation Configuration")
        title.setObjectName("SectionTitle")
        cl.addWidget(title)

        r1 = QHBoxLayout()
        r1.setSpacing(14)
        self.product_combo = QComboBox()
        self.product_combo.currentIndexChanged.connect(self._on_product_changed)
        r1.addLayout(self._labeled("Product", self.product_combo), stretch=2)

        self.override_price_chk = QCheckBox("Override price")
        self.override_price_chk.toggled.connect(lambda on: self.price_spin.setEnabled(on))
        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 1_000_000.0)
        self.price_spin.setDecimals(2)
        self.price_spin.setEnabled(False)
        p_box = QVBoxLayout()
        p_box.setSpacing(4)
        p_box.addWidget(self.override_price_chk)
        p_box.addWidget(self.price_spin)
        r1.addLayout(p_box, stretch=1)

        self.experiment_input = QLineEdit()
        self.experiment_input.setPlaceholderText("Optional, e.g. SoundX at 70")
        r1.addLayout(self._labeled("Experiment Name (optional)", self.experiment_input), stretch=2)
        cl.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(14)
        self.pop_source_combo = QComboBox()
        r2.addLayout(self._labeled("Customer Population Source", self.pop_source_combo), stretch=2)

        self.pop_size_spin = QSpinBox()
        self.pop_size_spin.setRange(1, 500)
        self.pop_size_spin.setValue(50)
        r2.addLayout(self._labeled("Population Size", self.pop_size_spin), stretch=1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("MOCK (Rule-based — NOT Gemini)", "mock")
        self.mode_combo.addItem(f"GEMINI ({self.settings.gemini_model})", "gemini")
        self.mode_combo.currentIndexChanged.connect(self._update_mode_banner)
        r2.addLayout(self._labeled("AI Provider / Mode", self.mode_combo), stretch=2)
        cl.addLayout(r2)

        # Controls
        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("Start Simulation")
        self.btn_start.setObjectName("PrimaryButton")
        self.btn_start.clicked.connect(self._on_start)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("DangerButton")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._on_cancel)

        self.btn_view_results = QPushButton("Open Results")
        self.btn_view_results.setEnabled(False)
        self.btn_view_results.clicked.connect(self._open_last_results)

        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_view_results)
        cl.addLayout(btn_row)
        root.addWidget(cfg_card)

        # Progress & counters
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.kpi_status = KpiCard("Status", "Idle", "Ready to run", COLORS["text_primary"])
        self.kpi_done = KpiCard("Evaluated", "0", "Completed customers", COLORS["accept"])
        self.kpi_total = KpiCard("Requested", "0", "Selected population", COLORS["text_primary"])
        self.kpi_failed = KpiCard("Failed", "0", "Recorded separately", COLORS["reject"])
        for k in (self.kpi_status, self.kpi_done, self.kpi_total, self.kpi_failed):
            kpi_row.addWidget(k)
        root.addLayout(kpi_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m (%p%)")
        root.addWidget(self.progress_bar)

        # Live log
        log_card = QFrame()
        log_card.setObjectName("Card")
        ll = QVBoxLayout(log_card)
        ll.setContentsMargins(14, 12, 14, 12)
        ll.addWidget(QLabel("Simulation Log"))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        ll.addWidget(self.log_view)
        root.addWidget(log_card, stretch=1)

        self._update_mode_banner()

    def _labeled(self, text: str, widget: QWidget) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px; font-weight: 600;")
        box.addWidget(lbl)
        box.addWidget(widget)
        return box

    def _update_mode_banner(self) -> None:
        mode = self.mode_combo.currentData()
        if mode == "mock":
            self.mode_banner.setObjectName("MockBanner")
            self.mode_banner_label.setText(
                "MOCK MODE ACTIVE — Evaluations are deterministic, rule-based estimates generated locally "
                "from price, budget, and personality. They are NOT generated by Gemini and are clearly tagged [MOCK]."
            )
        else:
            self.mode_banner.setObjectName("GeminiBanner")
            key_state = "API key configured" if self.settings.gemini_api_key else "API key NOT set in .env"
            self.mode_banner_label.setText(
                f"GEMINI MODE SELECTED — Model: {self.settings.gemini_model} ({key_state}). "
                "Evaluations are sent to Google Gemini in batches with automatic retries and rate-limit backoff."
            )
        self.mode_banner.style().unpolish(self.mode_banner)
        self.mode_banner.style().polish(self.mode_banner)

    def refresh(self) -> None:
        prev_pid = self.product_combo.currentData()
        self.product_combo.clear()
        conn = connect(self.settings.db_path)
        try:
            products = Repository(conn).list_products()
        finally:
            conn.close()
        for p in products:
            self.product_combo.addItem(f"{p.product_id} — {p.name} ({p.price:g} {p.currency})", p.product_id)
        if prev_pid:
            idx = self.product_combo.findData(prev_pid)
            if idx >= 0:
                self.product_combo.setCurrentIndex(idx)

        self.pop_source_combo.clear()
        cust_dir = self.settings.data_dir / "customers"
        if cust_dir.exists():
            for fp in sorted(cust_dir.glob("*.json")):
                self.pop_source_combo.addItem(fp.name, str(fp))
        self.pop_source_combo.addItem("Generate fresh (seed=42)", "__generate__")

    def select_product(self, product_id: str) -> None:
        self.refresh()
        idx = self.product_combo.findData(product_id)
        if idx >= 0:
            self.product_combo.setCurrentIndex(idx)

    def _on_product_changed(self) -> None:
        pid = self.product_combo.currentData()
        if not pid:
            return
        conn = connect(self.settings.db_path)
        try:
            p = Repository(conn).get_product(pid)
            if p:
                self.price_spin.setValue(p.price)
        finally:
            conn.close()

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{ts}] {msg}")

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def cancel_if_running(self) -> None:
        if self.is_running() and self._worker is not None:
            self._worker.cancel()

    def _on_start(self) -> None:
        pid = self.product_combo.currentData()
        if not pid:
            QMessageBox.warning(self, "No Product", "Please add or select a product first.")
            return

        mode = str(self.mode_combo.currentData())
        if mode == "gemini" and not self.settings.gemini_api_key:
            QMessageBox.warning(
                self,
                "Gemini API Key Missing",
                "GEMINI_API_KEY is not configured in .env.\nSwitch to MOCK mode or add your key to .env.",
            )
            return

        conn = connect(self.settings.db_path)
        try:
            product = Repository(conn).get_product(pid)
        finally:
            conn.close()
        if product is None:
            QMessageBox.warning(self, "Error", f"Product {pid} not found.")
            return

        if self.override_price_chk.isChecked():
            product = product.with_price(self.price_spin.value())

        count = self.pop_size_spin.value()
        src = self.pop_source_combo.currentData()
        try:
            if src and src != "__generate__" and Path(src).exists():
                customers = load_population(Path(src))[:count]
            else:
                customers = generate_population(count, seed=42)
        except Exception as exc:
            QMessageBox.critical(self, "Population Error", str(exc))
            return

        exp_name = self.experiment_input.text().strip() or None

        self.progress_bar.setRange(0, len(customers))
        self.progress_bar.setValue(0)
        self.kpi_status.set_value("Running", mode.upper(), COLORS["accent"])
        self.kpi_done.set_value("0")
        self.kpi_total.set_value(str(len(customers)))
        self.kpi_failed.set_value("0")
        self.btn_start.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_view_results.setEnabled(False)

        mode_desc = "MOCK (rule-based, NOT Gemini)" if mode == "mock" else f"GEMINI ({self.settings.gemini_model})"
        self._log(f"Starting {mode_desc} simulation for {product.name} at {product.price:g} {product.currency} ({len(customers)} customers)...")

        self._worker = SimulationWorker(
            db_path=self.settings.db_path,
            settings=self.settings,
            product=product,
            customers=customers,
            mode=mode,
            experiment_name=exp_name,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_run.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_cancel(self) -> None:
        if self._worker and self._worker.isRunning():
            self._log("Cancellation requested — finishing active batch safely...")
            self._worker.cancel()
            self.btn_cancel.setEnabled(False)

    def _on_progress(self, done: int, total: int) -> None:
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(done)
        self.kpi_done.set_value(str(done))

    def _on_finished(self, sim_id: int, status: str, evaluated: int, failed: int) -> None:
        self._last_sim_id = sim_id
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.btn_view_results.setEnabled(True)
        color = COLORS["accept"] if status == "completed" else COLORS["conditional"]
        self.kpi_status.set_value(status.title(), f"Sim #{sim_id}", color)
        self.kpi_done.set_value(str(evaluated))
        self.kpi_failed.set_value(str(failed))
        self._log(f"Simulation #{sim_id} {status}. Evaluated: {evaluated}, Failed: {failed}.")
        self.simulation_completed.emit(sim_id)

    def _on_failed(self, error: str) -> None:
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.kpi_status.set_value("Failed", "See log", COLORS["reject"])
        self._log(f"ERROR: {error}")
        QMessageBox.critical(self, "Simulation Failed", error)

    def _open_last_results(self) -> None:
        if self._last_sim_id is not None:
            self.simulation_completed.emit(self._last_sim_id)

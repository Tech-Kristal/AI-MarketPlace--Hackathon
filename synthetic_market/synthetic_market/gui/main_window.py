from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_NAME, api_key_source, resolve_api_key
from ..services import AppContext
from .pages_overview import CustomersPage, DashboardPage, ProductsPage, SettingsPage
from .pages_simulation import (
    ExperimentsPage,
    HistoryPage,
    NewSimulationPage,
    ResultsPage,
    SegmentationPage,
)


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 840)
        self.setMinimumSize(1080, 680)

        self.pages: dict[str, QWidget] = {}
        self._order: list[str] = []
        self.stack = QStackedWidget()

        factories = [
            ("Dashboard", DashboardPage),
            ("Products", ProductsPage),
            ("Customers", CustomersPage),
            ("New Simulation", NewSimulationPage),
            ("Simulation Results", ResultsPage),
            ("Customer Segmentation", SegmentationPage),
            ("Price Experiments", ExperimentsPage),
            ("Simulation History", HistoryPage),
            ("Settings", SettingsPage),
        ]
        for name, factory in factories:
            page = factory(ctx)
            self.pages[name] = page
            self._order.append(name)
            self.stack.addWidget(page)
            if hasattr(page, "open_simulation"):
                page.open_simulation.connect(self.open_simulation_results)

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(230)
        for name in self._order:
            QListWidgetItem(name, self.nav)
        self.nav.currentRowChanged.connect(self._on_nav_changed)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(240)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(8, 18, 8, 14)
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        side_layout.addWidget(title)
        side_layout.addWidget(self.nav, 1)
        self.provider_label = QLabel()
        self.provider_label.setObjectName("subtle")
        self.provider_label.setWordWrap(True)
        self.provider_label.setContentsMargins(12, 0, 12, 0)
        side_layout.addWidget(self.provider_label)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

        self.show_page("Dashboard")
        self.update_provider_label()

    # ----- navigation ---------------------------------------------------------
    def show_page(self, name: str) -> None:
        if name not in self.pages:
            return
        self.nav.setCurrentRow(self._order.index(name))

    def _on_nav_changed(self, row: int) -> None:
        if row < 0:
            return
        name = self._order[row]
        self.stack.setCurrentWidget(self.pages[name])
        self.pages[name].refresh()
        self.update_provider_label()

    def open_simulation_results(self, sim_id: str) -> None:
        results: ResultsPage = self.pages["Simulation Results"]  # type: ignore[assignment]
        results.select_simulation(sim_id)
        self.show_page("Simulation Results")

    def update_provider_label(self) -> None:
        settings = self.ctx.settings
        if resolve_api_key(settings):
            self.provider_label.setText(f"Gemini key active · {api_key_source(settings)}")
        else:
            self.provider_label.setText("No API key · Mock provider available offline")

    # ----- lifecycle ----------------------------------------------------------
    def closeEvent(self, event) -> None:  # noqa: N802
        for task in list(self.ctx.active_tasks):  # let running jobs stop cleanly before the app exits
            task.cancel()
            task.wait()
        self.ctx.close()
        super().closeEvent(event)

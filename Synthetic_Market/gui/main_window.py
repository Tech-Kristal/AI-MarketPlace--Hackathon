from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from gui.icons import make_icon, render_svg_pixmap
from gui.pages.add_product_page import AddProductPage
from gui.pages.customer_population_page import CustomerPopulationPage
from gui.pages.dashboard_page import DashboardPage
from gui.pages.market_results_page import MarketResultsPage
from gui.pages.price_experiments_page import PriceExperimentsPage
from gui.pages.product_library_page import ProductLibraryPage
from gui.pages.settings_page import SettingsPage
from gui.pages.simulation_center_page import SimulationCenterPage
from gui.theme import APP_VERSION, COLORS

NAV_ITEMS = [
    ("dashboard", "Dashboard", "Overview of synthetic research activity and recent results", "dashboard", "WORKSPACE"),
    ("product_library", "Products", "Manage product catalog, images, and attributes", "products", "WORKSPACE"),
    ("simulation_center", "Simulations", "Configure and run MOCK or Gemini market evaluations", "simulations", "RESEARCH"),
    ("market_results", "Market Results", "Acceptance metrics, segments, objections, and exports", "results", "RESEARCH"),
    ("price_experiments", "Price Experiments", "Compare price elasticity across the same population", "pricing", "RESEARCH"),
    ("customer_population", "Customer Population", "Inspect and generate reproducible synthetic cohorts", "population", "RESEARCH"),
    ("settings", "Settings", "Runtime configuration and environment status", "settings", "SYSTEM"),
]

EXTRA_PAGE_TITLES = {
    "add_product": ("Add Product", "Extract from URL, analyze images, or enter specifications manually"),
}


class MainWindow(QMainWindow):
    """Primary application shell. Page classes and their public signals stay unchanged."""

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.setWindowTitle("Synthetic Market")
        self.resize(1400, 900)
        self.setMinimumSize(1120, 720)

        self._nav_buttons: dict[str, QPushButton] = {}
        self._nav_icons: dict[str, str] = {}
        self._page_indices: dict[str, int] = {}
        self._page_titles: dict[str, tuple[str, str]] = {
            key: (label, subtitle) for key, label, subtitle, _icon, _section in NAV_ITEMS
        }
        self._page_titles.update(EXTRA_PAGE_TITLES)

        self._build_ui()
        self.navigate("dashboard")

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Persistent left navigation.
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(232)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(0, 20, 0, 16)
        sb.setSpacing(0)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(18, 0, 16, 0)
        brand_row.setSpacing(10)

        brand_mark = QFrame()
        brand_mark.setObjectName("BrandMark")
        brand_mark.setFixedSize(34, 34)
        mark_layout = QVBoxLayout(brand_mark)
        mark_layout.setContentsMargins(8, 8, 8, 8)
        mark = QLabel()
        mark.setPixmap(render_svg_pixmap("logo", "#FFFFFF", 20))
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark_layout.addWidget(mark)
        brand_row.addWidget(brand_mark)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand = QLabel("Synthetic Market")
        brand.setObjectName("BrandTitle")
        sub = QLabel("RESEARCH WORKSPACE")
        sub.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand)
        brand_text.addWidget(sub)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        sb.addLayout(brand_row)
        sb.addSpacing(22)

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setContentsMargins(0, 0, 0, 0)
        sb.addWidget(divider)
        sb.addSpacing(10)

        current_section = None
        for key, label, _subtitle, icon_name, section in NAV_ITEMS:
            if section != current_section:
                sec_label = QLabel(section)
                sec_label.setObjectName("NavSectionLabel")
                sb.addWidget(sec_label)
                current_section = section

            button = QPushButton(label)
            button.setObjectName("NavButton")
            button.setIcon(make_icon(icon_name, COLORS["text_muted"], COLORS["accent"], 18))
            button.setIconSize(QSize(18, 18))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(38)
            button.setProperty("active", False)
            button.clicked.connect(lambda _=False, page_key=key: self.navigate(page_key))
            self._nav_buttons[key] = button
            self._nav_icons[key] = icon_name
            sb.addWidget(button)

        sb.addStretch()

        # Small connection summary is intentionally informational, not a second control panel.
        connection = QFrame()
        connection.setObjectName("ConnectionCard")
        connection_layout = QVBoxLayout(connection)
        connection_layout.setContentsMargins(11, 10, 11, 10)
        connection_layout.setSpacing(4)

        ai_ready = bool(self.settings.gemini_api_key)
        connection_title = QLabel("Gemini API configured" if ai_ready else "Local simulation mode")
        connection_title.setObjectName("ConnectionTitle")
        connection_detail = QLabel(
            self.settings.gemini_model if ai_ready else "Add an API key to enable Gemini"
        )
        connection_detail.setObjectName("ConnectionDetail")
        connection_detail.setWordWrap(True)
        connection_layout.addWidget(connection_title)
        connection_layout.addWidget(connection_detail)

        connection_wrap = QVBoxLayout()
        connection_wrap.setContentsMargins(12, 0, 12, 0)
        connection_wrap.addWidget(connection)
        sb.addLayout(connection_wrap)

        version_label = QLabel(f"VERSION  {APP_VERSION}")
        version_label.setObjectName("VersionLabel")
        version_label.setContentsMargins(18, 10, 12, 0)
        sb.addWidget(version_label)
        outer.addWidget(sidebar)

        # Page area and compact page header.
        content = QWidget()
        content.setObjectName("MainContent")
        content_col = QVBoxLayout(content)
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(76)
        topbar_layout = QHBoxLayout(topbar)
        topbar_layout.setContentsMargins(28, 10, 28, 10)
        topbar_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.page_title_lbl = QLabel("Dashboard")
        self.page_title_lbl.setObjectName("PageTitle")
        self.page_subtitle_lbl = QLabel("")
        self.page_subtitle_lbl.setObjectName("PageSubtitle")
        title_col.addWidget(self.page_title_lbl)
        title_col.addWidget(self.page_subtitle_lbl)
        topbar_layout.addLayout(title_col)
        topbar_layout.addStretch()

        self.status_pill = QLabel("LOCAL DATABASE")
        self.status_pill.setObjectName("StatusText")
        topbar_layout.addWidget(self.status_pill)

        self.header_cta = QPushButton("New Simulation")
        self.header_cta.setObjectName("PrimaryButton")
        self.header_cta.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_cta.clicked.connect(lambda: self.navigate("simulation_center"))
        topbar_layout.addWidget(self.header_cta)
        content_col.addWidget(topbar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("PageStack")

        # Keep the same page objects, constructors, signals, and routes so the
        # rest of the application does not need to change when this GUI is replaced.
        self.dashboard_page = DashboardPage(self.settings)
        self.add_product_page = AddProductPage(self.settings)
        self.product_library_page = ProductLibraryPage(self.settings)
        self.simulation_center_page = SimulationCenterPage(self.settings)
        self.market_results_page = MarketResultsPage(self.settings)
        self.price_experiments_page = PriceExperimentsPage(self.settings)
        self.customer_population_page = CustomerPopulationPage(self.settings)
        self.settings_page = SettingsPage(self.settings)

        pages = [
            ("dashboard", self.dashboard_page),
            ("add_product", self.add_product_page),
            ("product_library", self.product_library_page),
            ("simulation_center", self.simulation_center_page),
            ("market_results", self.market_results_page),
            ("price_experiments", self.price_experiments_page),
            ("customer_population", self.customer_population_page),
            ("settings", self.settings_page),
        ]
        for key, page_widget in pages:
            self._page_indices[key] = self.stack.addWidget(page_widget)

        for table in self.stack.findChildren(QTableWidget):
            table.horizontalHeader().setDefaultAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )

        content_col.addWidget(self.stack, stretch=1)
        outer.addWidget(content, stretch=1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # Existing event wiring retained.
        self.dashboard_page.navigate_requested.connect(self.navigate)
        self.dashboard_page.open_simulation_results.connect(self._open_results)
        self.add_product_page.product_saved.connect(self._on_product_saved)
        self.product_library_page.add_product_requested.connect(lambda: self.navigate("add_product"))
        self.product_library_page.edit_product_requested.connect(self._on_edit_product)
        self.product_library_page.simulate_product_requested.connect(self._on_simulate_product)
        self.simulation_center_page.simulation_completed.connect(self._on_simulation_completed)

    def navigate(self, key: str) -> None:
        if key not in self._page_indices:
            return
        self.stack.setCurrentIndex(self._page_indices[key])

        active_nav_key = "product_library" if key == "add_product" else key
        for button_key, button in self._nav_buttons.items():
            active = button_key == active_nav_key
            button.setProperty("active", active)
            icon_color = COLORS["accent"] if active else COLORS["text_muted"]
            button.setIcon(make_icon(self._nav_icons[button_key], icon_color, icon_color, 18))
            button.style().unpolish(button)
            button.style().polish(button)

        title, subtitle = self._page_titles[key]
        self.page_title_lbl.setText(title)
        self.page_subtitle_lbl.setText(subtitle)
        self.header_cta.setVisible(key != "simulation_center")

        page = self.stack.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()

    def _on_product_saved(self, product_id: str) -> None:
        self.status_bar.showMessage(f"Saved product {product_id}", 5000)
        self.navigate("product_library")

    def _on_edit_product(self, product) -> None:
        self.navigate("add_product")
        self.add_product_page.load_product_for_edit(product)
        self.page_title_lbl.setText("Edit Product")
        self.page_subtitle_lbl.setText(f"{product.name} ({product.product_id})")

    def _on_simulate_product(self, product_id: str) -> None:
        self.navigate("simulation_center")
        self.simulation_center_page.select_product(product_id)

    def _on_simulation_completed(self, sim_id: int) -> None:
        self.status_bar.showMessage(f"Simulation #{sim_id} completed", 6000)
        self._open_results(sim_id)

    def _open_results(self, sim_id: int) -> None:
        self.navigate("market_results")
        self.market_results_page.refresh(select_sim_id=sim_id)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.simulation_center_page.is_running():
            reply = QMessageBox.question(
                self,
                "Simulation Running",
                "A simulation is currently running in the background.\nCancel it and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.simulation_center_page.cancel_if_running()
        event.accept()

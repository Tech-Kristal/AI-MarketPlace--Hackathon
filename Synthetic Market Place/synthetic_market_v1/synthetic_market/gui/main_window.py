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

# (key, label, subtitle, icon_name, section)
NAV_ITEMS = [
    ("dashboard", "Dashboard", "Overview of synthetic research activity and recent results", "dashboard", "WORKSPACE"),
    ("product_library", "Products", "Manage product catalog, images, and attributes", "products", "WORKSPACE"),
    ("simulation_center", "Simulations", "Configure and run MOCK or Gemini market evaluations", "simulations", "RESEARCH"),
    ("market_results", "Market Results", "Acceptance metrics, segments, objections, and exports", "results", "RESEARCH"),
    ("price_experiments", "Price Experiments", "Compare price elasticity across the same population", "pricing", "RESEARCH"),
    ("customer_population", "Customer Population", "Inspect and generate reproducible synthetic cohorts", "population", "RESEARCH"),
    ("settings", "Settings", "Runtime configuration and environment status", "settings", "SYSTEM"),
]

# Extra route metadata (pages accessible from buttons without crowding sidebar)
EXTRA_PAGE_TITLES = {
    "add_product": ("Add Product", "Extract from URL, analyze images, or enter specifications manually"),
}


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.setWindowTitle("Synthetic Market")
        self.resize(1360, 860)
        self.setMinimumSize(1080, 680)

        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_indices: dict[str, int] = {}
        self._page_titles: dict[str, tuple[str, str]] = {
            k: (label, subtitle) for k, label, subtitle, _icon, _sec in NAV_ITEMS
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

        # ---- Sidebar ----
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(224)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(12, 16, 12, 14)
        sb.setSpacing(2)

        # Brand mark + title
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(6, 0, 6, 0)
        brand_row.setSpacing(10)

        logo_box = QLabel()
        logo_box.setFixedSize(26, 26)
        logo_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_box.setStyleSheet(
            f"background-color: {COLORS['accent_soft']}; border: 1px solid {COLORS['accent_border']};"
            "border-radius: 6px;"
        )
        logo_box.setPixmap(render_svg_pixmap("logo", COLORS["accent"], 14))
        brand_row.addWidget(logo_box)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand = QLabel("Synthetic Market")
        brand.setObjectName("BrandTitle")
        sub = QLabel("Consumer Research")
        sub.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand)
        brand_text.addWidget(sub)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        sb.addLayout(brand_row)
        sb.addSpacing(14)

        # Navigation items grouped cleanly
        current_section = None
        for key, label, _subtitle, icon_name, section in NAV_ITEMS:
            if section != current_section:
                if current_section is not None:
                    sb.addSpacing(8)
                sec_lbl = QLabel(section)
                sec_lbl.setObjectName("NavSectionLabel")
                sb.addWidget(sec_lbl)
                current_section = section

            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setIcon(make_icon(icon_name, COLORS["text_secondary"], COLORS["text_primary"], 15))
            btn.setIconSize(QSize(15, 15))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("active", False)
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self._nav_buttons[key] = btn
            sb.addWidget(btn)

        sb.addStretch()

        # Quiet divider + provider status + version at bottom
        div = QFrame()
        div.setObjectName("Divider")
        sb.addWidget(div)
        sb.addSpacing(10)

        ai_ready = bool(self.settings.gemini_api_key)
        ai_dot_color = COLORS["accent"] if ai_ready else COLORS["conditional"]
        ai_row = QHBoxLayout()
        ai_row.setContentsMargins(6, 0, 6, 0)
        ai_row.setSpacing(6)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {ai_dot_color}; font-size: 9px;")
        ai_lbl = QLabel("Gemini Ready" if ai_ready else "MOCK Mode (No API Key)")
        ai_lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px; font-weight: 500;")
        ai_row.addWidget(dot)
        ai_row.addWidget(ai_lbl)
        ai_row.addStretch()
        sb.addLayout(ai_row)

        ver_lbl = QLabel(f"Synthetic Market v{APP_VERSION}")
        ver_lbl.setObjectName("VersionLabel")
        ver_lbl.setContentsMargins(6, 2, 6, 0)
        sb.addWidget(ver_lbl)
        outer.addWidget(sidebar)

        # ---- Main content column ----
        content_col = QVBoxLayout()
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(0)

        # Top header bar
        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(60)
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(24, 8, 24, 8)
        tb.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self.page_title_lbl = QLabel("Dashboard")
        self.page_title_lbl.setObjectName("PageTitle")
        self.page_subtitle_lbl = QLabel("")
        self.page_subtitle_lbl.setObjectName("PageSubtitle")
        title_col.addWidget(self.page_title_lbl)
        title_col.addWidget(self.page_subtitle_lbl)
        tb.addLayout(title_col)
        tb.addStretch()

        self.status_pill = QLabel("Local SQLite")
        self.status_pill.setStyleSheet(
            f"background-color: {COLORS['bg_surface']}; color: {COLORS['text_secondary']};"
            f"border: 1px solid {COLORS['border']}; border-radius: 5px;"
            "padding: 3px 9px; font-size: 11px; font-weight: 500;"
        )
        tb.addWidget(self.status_pill)

        self.header_cta = QPushButton("New Simulation")
        self.header_cta.setObjectName("PrimaryButton")
        self.header_cta.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_cta.clicked.connect(lambda: self.navigate("simulation_center"))
        tb.addWidget(self.header_cta)

        content_col.addWidget(topbar)

        # Pages stack
        self.stack = QStackedWidget()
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
        for key, widget in pages:
            self._page_indices[key] = self.stack.addWidget(widget)

        content_col.addWidget(self.stack, stretch=1)
        outer.addLayout(content_col, stretch=1)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # Cross-page signals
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

        # Highlight "Products" when viewing add_product sub-page
        active_nav_key = "product_library" if key == "add_product" else key
        for btn_key, btn in self._nav_buttons.items():
            active = btn_key == active_nav_key
            btn.setProperty("active", active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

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

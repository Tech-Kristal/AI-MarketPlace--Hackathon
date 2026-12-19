from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from database.db import connect
from database.repository import Repository
from gui.theme import COLORS
from gui.widgets.image_preview import load_safe_pixmap
from models.product import Product
from services.image_storage import resolve_image_path


class ProductDetailDialog(QDialog):
    def __init__(self, product: Product, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Product Details — {product.name}")
        self.resize(620, 520)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header + thumbnail
        hdr = QHBoxLayout()
        thumb = QLabel()
        thumb.setFixedSize(120, 120)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet(
            f"background-color: {COLORS['bg_input']}; border: 1px solid {COLORS['border']}; "
            f"border-radius: 8px; color: {COLORS['text_muted']};"
        )
        if product.image_paths:
            resolved = resolve_image_path(product.image_paths[0], settings.data_dir)
            pm = load_safe_pixmap(resolved, 112, 112)
            if pm:
                thumb.setPixmap(pm)
            else:
                thumb.setText("Image\nmissing")
        else:
            thumb.setText("No image")
        hdr.addWidget(thumb)

        info = QVBoxLayout()
        title = QLabel(product.name)
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        info.addWidget(title)
        info.addWidget(QLabel(f"ID: {product.product_id}   •   Category: {product.category}"))
        price_lbl = QLabel(f"Price: {product.price:g} {product.currency}")
        price_lbl.setStyleSheet(f"color: {COLORS['accept']}; font-weight: 700; font-size: 15px;")
        info.addWidget(price_lbl)
        if product.brand:
            info.addWidget(QLabel(f"Brand: {product.brand}"))
        if product.warranty:
            info.addWidget(QLabel(f"Warranty: {product.warranty}"))
        info.addStretch()
        hdr.addLayout(info, stretch=1)
        layout.addLayout(hdr)

        browser = QTextBrowser()
        lines = []
        if product.description:
            lines.append(f"<h3>Description</h3><p>{product.description}</p>")
        if product.quality_description:
            lines.append(f"<h3>Quality</h3><p>{product.quality_description}</p>")
        meta_rows = []
        for label, val in (
            ("Material", product.material),
            ("Durability", product.durability),
            ("Warranty", product.warranty),
            ("Source URL", product.source_url),
        ):
            if val:
                meta_rows.append(f"<li><b>{label}:</b> {val}</li>")
        if meta_rows:
            lines.append("<h3>Attributes</h3><ul>" + "".join(meta_rows) + "</ul>")
        if product.features:
            feats = "".join(f"<li><b>{k}:</b> {v}</li>" for k, v in product.features.items())
            lines.append(f"<h3>Features</h3><ul>{feats}</ul>")
        if product.specifications:
            specs = "".join(f"<li><b>{k}:</b> {v}</li>" for k, v in product.specifications.items())
            lines.append(f"<h3>Specifications</h3><ul>{specs}</ul>")
        if product.target_audience:
            lines.append(f"<h3>Target Audience</h3><p>{', '.join(product.target_audience)}</p>")
        if product.notes:
            lines.append(f"<h3>Notes</h3><p>{product.notes}</p>")
        if product.field_sources:
            src_items = "".join(f"<li><b>{k}:</b> {v}</li>" for k, v in product.field_sources.items())
            lines.append(f"<h3>Information Sources</h3><ul>{src_items}</ul>")
        browser.setHtml("".join(lines) or "<p>No additional details recorded.</p>")
        layout.addWidget(browser, stretch=1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class ProductLibraryPage(QWidget):
    edit_product_requested = Signal(object)       # Product
    simulate_product_requested = Signal(str)      # product_id
    add_product_requested = Signal()

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._products: list[Product] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        top_bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by name, category, brand, or ID...")
        self.search_input.textChanged.connect(self._render_cards)
        top_bar.addWidget(self.search_input, stretch=1)

        self.count_label = QLabel("0 products")
        self.count_label.setObjectName("MutedLabel")
        top_bar.addWidget(self.count_label)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.refresh)
        top_bar.addWidget(btn_refresh)

        btn_add = QPushButton("Add Product")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self.add_product_requested.emit)
        top_bar.addWidget(btn_add)
        root.addLayout(top_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(16)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.scroll.setWidget(self.grid_host)
        root.addWidget(self.scroll, stretch=1)

    def refresh(self) -> None:
        conn = connect(self.settings.db_path)
        try:
            repo = Repository(conn)
            self._products = repo.list_products()
        finally:
            conn.close()
        self._render_cards()

    def _render_cards(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        query = self.search_input.text().strip().lower()
        filtered = [
            p for p in self._products
            if not query
            or query in p.name.lower()
            or query in p.category.lower()
            or query in p.product_id.lower()
            or query in p.brand.lower()
        ]
        self.count_label.setText(f"{len(filtered)} product{'s' if len(filtered) != 1 else ''}")

        if not filtered:
            empty = QLabel(
                "No products found. Click '+ Add Product' to add one from a URL, images, or manually."
            )
            empty.setObjectName("MutedLabel")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, 3)
            return

        cols = 3
        for idx, product in enumerate(filtered):
            card = self._build_card(product)
            self.grid.addWidget(card, idx // cols, idx % cols)
        self.grid.setRowStretch((len(filtered) // cols) + 1, 1)

    def _build_card(self, product: Product) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setMinimumWidth(260)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # Thumbnail
        img_lbl = QLabel()
        img_lbl.setFixedHeight(140)
        img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img_lbl.setStyleSheet(
            f"background-color: {COLORS['bg_input']}; border: 1px solid {COLORS['border']};"
            f"border-radius: 6px; color: {COLORS['text_muted']}; font-size: 11px;"
        )
        if product.image_paths:
            resolved = resolve_image_path(product.image_paths[0], self.settings.data_dir)
            pm = load_safe_pixmap(resolved, 220, 130)
            if pm:
                img_lbl.setPixmap(pm)
            else:
                img_lbl.setText("Image unavailable")
        else:
            img_lbl.setText("No product image")
        layout.addWidget(img_lbl)

        # Header
        hdr = QHBoxLayout()
        pid_lbl = QLabel(product.product_id)
        pid_lbl.setStyleSheet(
            f"background-color: {COLORS['bg_elevated']}; color: {COLORS['text_secondary']};"
            f"border: 1px solid {COLORS['border']}; border-radius: 4px; padding: 1px 6px; font-size: 10.5px; font-weight: 600;"
        )
        cat_lbl = QLabel(product.category)
        cat_lbl.setStyleSheet(f"color: {COLORS['info']}; font-size: 11px; font-weight: 600;")
        hdr.addWidget(pid_lbl)
        hdr.addStretch()
        hdr.addWidget(cat_lbl)
        layout.addLayout(hdr)

        name_lbl = QLabel(product.name)
        name_lbl.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 14px; font-weight: 600;")
        name_lbl.setWordWrap(True)
        layout.addWidget(name_lbl)

        price_lbl = QLabel(f"{product.price:g} {product.currency}")
        price_lbl.setStyleSheet(f"color: {COLORS['accept']}; font-size: 14px; font-weight: 600;")
        layout.addWidget(price_lbl)

        warranty_text = product.warranty or "Not specified"
        meta_lbl = QLabel(f"Warranty: {warranty_text}")
        meta_lbl.setObjectName("MutedLabel")
        layout.addWidget(meta_lbl)

        if product.image_paths:
            img_count = len(product.image_paths)
            ic_lbl = QLabel(f"{img_count} saved image{'s' if img_count != 1 else ''}")
            ic_lbl.setStyleSheet(f"color: {COLORS['violet']}; font-size: 11px;")
            layout.addWidget(ic_lbl)

        layout.addStretch()

        # Buttons row 1
        row1 = QHBoxLayout()
        row1.setSpacing(6)
        btn_view = QPushButton("View")
        btn_view.clicked.connect(lambda _=False, p=product: self._view_product(p))
        btn_edit = QPushButton("Edit")
        btn_edit.clicked.connect(lambda _=False, p=product: self.edit_product_requested.emit(p))
        btn_del = QPushButton("Delete")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(lambda _=False, p=product: self._delete_product(p))
        row1.addWidget(btn_view)
        row1.addWidget(btn_edit)
        row1.addWidget(btn_del)
        layout.addLayout(row1)

        # Simulate CTA
        btn_sim = QPushButton("Run Simulation")
        btn_sim.setObjectName("PrimaryButton")
        btn_sim.clicked.connect(lambda _=False, pid=product.product_id: self.simulate_product_requested.emit(pid))
        layout.addWidget(btn_sim)

        return card

    def _view_product(self, product: Product) -> None:
        dlg = ProductDetailDialog(product, self.settings, self)
        dlg.exec()

    def _delete_product(self, product: Product) -> None:
        reply = QMessageBox.question(
            self,
            "Delete Product",
            f"Delete '{product.name}' ({product.product_id})?\n\n"
            "All associated simulations and evaluations for this product will also be removed.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        conn = connect(self.settings.db_path)
        try:
            Repository(conn).delete_product(product.product_id)
        except Exception as exc:
            QMessageBox.critical(self, "Database Error", f"Failed to delete product:\n{exc}")
            return
        finally:
            conn.close()
        self.refresh()

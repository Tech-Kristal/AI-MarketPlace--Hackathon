from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from database.db import connect
from database.repository import Repository
from gui.theme import COLORS
from gui.widgets.image_preview import ImageCard, load_pixmap_from_bytes
from gui.widgets.source_badge import SourceBadge
from gui.workers import ImageAnalysisWorker, UrlExtractWorker
from models.product import Product
from services.image_storage import (
    is_allowed_image,
    resolve_image_path,
    save_image_bytes,
    save_uploaded_image,
)


def _dict_to_lines(d: dict[str, Any]) -> str:
    return "\n".join(f"{k}: {v}" for k, v in d.items())


def _lines_to_dict(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not k:
                continue
            if v.lower() in ("true", "yes"):
                out[k] = True
            elif v.lower() in ("false", "no"):
                out[k] = False
            else:
                try:
                    out[k] = int(v)
                except ValueError:
                    try:
                        out[k] = float(v)
                    except ValueError:
                        out[k] = v
        else:
            out[line] = True
    return out


class AddProductPage(QWidget):
    product_saved = Signal(str)  # product_id

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings

        # Working draft state (never persisted until Confirm & Save)
        self._draft_images: list[str] = []           # local paths or stored relative paths
        self._url_image_bytes: tuple[bytes, str] | None = None
        self._draft_source_url: str = ""
        self._draft_sources: dict[str, str] = {}
        self._editing_product_id: str | None = None

        self._url_worker: UrlExtractWorker | None = None
        self._img_worker: ImageAnalysisWorker | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(12)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, stretch=1)

        # Page 0: Input methods (URL / Images / Manual)
        self.input_view = self._build_input_view()
        self.stack.addWidget(self.input_view)

        # Page 1: Editable Product Review screen
        self.review_view = self._build_review_view()
        self.stack.addWidget(self.review_view)

    # ------------------------------------------------------------------
    # Input view (3 methods)
    # ------------------------------------------------------------------
    def _build_input_view(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_url_tab(), "Product URL")
        self.tabs.addTab(self._build_images_tab(), "Product Images")
        self.tabs.addTab(self._build_manual_tab(), "Manual Entry")
        layout.addWidget(self.tabs, stretch=1)
        return container

    def _build_url_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        info = QFrame()
        info.setObjectName("InfoBanner")
        il = QVBoxLayout(info)
        il.setContentsMargins(14, 10, 14, 10)
        lbl = QLabel(
            "Paste a public product webpage URL. Synthetic Market extracts JSON-LD and Open Graph metadata "
            "(name, description, price, currency, image). Login walls, CAPTCHAs, and anti-bot pages are never bypassed."
        )
        lbl.setWordWrap(True)
        il.addWidget(lbl)
        layout.addWidget(info)

        row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com/product/wireless-headphones")
        self.url_input.returnPressed.connect(self._on_extract_url)
        row.addWidget(self.url_input, stretch=1)

        self.btn_extract = QPushButton("Extract Product Info")
        self.btn_extract.setObjectName("PrimaryButton")
        self.btn_extract.clicked.connect(self._on_extract_url)
        row.addWidget(self.btn_extract)
        layout.addLayout(row)

        self.url_status_banner = QFrame()
        self.url_status_banner.setObjectName("SubCard")
        usl = QVBoxLayout(self.url_status_banner)
        usl.setContentsMargins(14, 10, 14, 10)
        self.url_status_label = QLabel("Enter a public URL above to begin.")
        self.url_status_label.setWordWrap(True)
        usl.addWidget(self.url_status_label)
        layout.addWidget(self.url_status_banner)

        # Preview area
        prev_card = QFrame()
        prev_card.setObjectName("Card")
        pl = QHBoxLayout(prev_card)
        pl.setContentsMargins(16, 16, 16, 16)
        pl.setSpacing(16)

        self.url_img_preview = QLabel("Image preview\nwill appear here")
        self.url_img_preview.setFixedSize(180, 180)
        self.url_img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.url_img_preview.setStyleSheet(
            f"background-color: {COLORS['bg_input']}; border: 1px dashed {COLORS['border_strong']};"
            f"border-radius: 6px; color: {COLORS['text_muted']}; font-size: 11px;"
        )
        pl.addWidget(self.url_img_preview)

        self.url_summary_label = QLabel("No product extracted yet.")
        self.url_summary_label.setWordWrap(True)
        self.url_summary_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        pl.addWidget(self.url_summary_label, stretch=1)
        layout.addWidget(prev_card)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_url_review = QPushButton("Review Extracted Product")
        self.btn_url_review.setObjectName("PrimaryButton")
        self.btn_url_review.setEnabled(False)
        self.btn_url_review.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        btn_row.addWidget(self.btn_url_review)
        layout.addLayout(btn_row)
        layout.addStretch()
        return tab

    def _build_images_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        info = QFrame()
        info.setObjectName("InfoBanner")
        il = QVBoxLayout(info)
        il.setContentsMargins(14, 10, 14, 10)
        lbl = QLabel(
            "Upload one or more product images (PNG, JPG, JPEG, WEBP). "
            "Optionally use Gemini Vision to identify strictly visible product characteristics. "
            "Warranty, price, material composition, and quality claims are never invented from images."
        )
        lbl.setWordWrap(True)
        il.addWidget(lbl)
        layout.addWidget(info)

        controls = QHBoxLayout()
        btn_upload = QPushButton("Upload Images...")
        btn_upload.setObjectName("PrimaryButton")
        btn_upload.clicked.connect(self._on_upload_images)
        controls.addWidget(btn_upload)

        self.btn_analyze_images = QPushButton("Analyze Visible Characteristics (Gemini)")
        self.btn_analyze_images.clicked.connect(self._on_analyze_images)
        self.btn_analyze_images.setEnabled(False)
        controls.addWidget(self.btn_analyze_images)

        controls.addStretch()

        btn_clear_imgs = QPushButton("Clear All")
        btn_clear_imgs.clicked.connect(self._clear_draft_images)
        controls.addWidget(btn_clear_imgs)
        layout.addLayout(controls)

        self.img_status_label = QLabel("No images uploaded yet.")
        self.img_status_label.setObjectName("MutedLabel")
        self.img_status_label.setWordWrap(True)
        layout.addWidget(self.img_status_label)

        # Thumbnail strip in scroll area
        self.img_scroll = QScrollArea()
        self.img_scroll.setWidgetResizable(True)
        self.img_scroll.setMinimumHeight(210)
        self.img_strip_host = QWidget()
        self.img_strip_layout = QHBoxLayout(self.img_strip_host)
        self.img_strip_layout.setContentsMargins(6, 6, 6, 6)
        self.img_strip_layout.setSpacing(12)
        self.img_strip_layout.addStretch()
        self.img_scroll.setWidget(self.img_strip_host)
        layout.addWidget(self.img_scroll)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_to_review = QPushButton("Continue to Review")
        btn_to_review.setObjectName("PrimaryButton")
        btn_to_review.clicked.connect(self._open_review_from_images)
        btn_row.addWidget(btn_to_review)
        layout.addLayout(btn_row)
        layout.addStretch()
        return tab

    def _build_manual_tab(self) -> QWidget:
        tab = QWidget()
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(16, 14, 16, 14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        form = QVBoxLayout(host)
        form.setSpacing(10)

        hint = QLabel(
            "Enter all known product details manually. When you click 'Proceed to Review', "
            "you can verify every field and see any missing information highlighted before saving."
        )
        hint.setObjectName("MutedLabel")
        hint.setWordWrap(True)
        form.addWidget(hint)

        # Row 1: Name, Category, Brand
        r1 = QHBoxLayout()
        self.m_name = QLineEdit()
        self.m_name.setPlaceholderText("e.g. SoundX Pro Headphones")
        self.m_category = QLineEdit()
        self.m_category.setPlaceholderText("e.g. Electronics")
        self.m_brand = QLineEdit()
        self.m_brand.setPlaceholderText("e.g. SoundX")
        r1.addLayout(self._labeled("Product Name *", self.m_name))
        r1.addLayout(self._labeled("Category *", self.m_category))
        r1.addLayout(self._labeled("Brand", self.m_brand))
        form.addLayout(r1)

        # Row 2: Price, Currency, Warranty
        r2 = QHBoxLayout()
        self.m_price = QDoubleSpinBox()
        self.m_price.setRange(0.01, 1_000_000.0)
        self.m_price.setDecimals(2)
        self.m_price.setValue(49.99)
        self.m_currency = QComboBox()
        self.m_currency.addItems(["USD", "EUR", "GBP", "JPY", "INR", "CAD", "AUD"])
        self.m_warranty = QLineEdit()
        self.m_warranty.setPlaceholderText("e.g. 2 years")
        r2.addLayout(self._labeled("Price *", self.m_price))
        r2.addLayout(self._labeled("Currency *", self.m_currency))
        r2.addLayout(self._labeled("Warranty Period", self.m_warranty))
        form.addLayout(r2)

        # Row 3: Material, Durability, Target audience
        r3 = QHBoxLayout()
        self.m_material = QLineEdit()
        self.m_material.setPlaceholderText("e.g. Aluminum & vegan leather")
        self.m_durability = QLineEdit()
        self.m_durability.setPlaceholderText("e.g. IPX4 splash resistant")
        self.m_audience = QLineEdit()
        self.m_audience.setPlaceholderText("Comma-separated, e.g. students, travelers")
        r3.addLayout(self._labeled("Material", self.m_material))
        r3.addLayout(self._labeled("Durability", self.m_durability))
        r3.addLayout(self._labeled("Target Audience", self.m_audience))
        form.addLayout(r3)

        # Descriptions
        self.m_description = QPlainTextEdit()
        self.m_description.setPlaceholderText("Core product description...")
        self.m_description.setFixedHeight(70)
        form.addLayout(self._labeled("Product Description", self.m_description))

        self.m_quality = QPlainTextEdit()
        self.m_quality.setPlaceholderText("Build quality, finish, or testing claims...")
        self.m_quality.setFixedHeight(60)
        form.addLayout(self._labeled("Quality Description", self.m_quality))

        r4 = QHBoxLayout()
        self.m_features = QPlainTextEdit()
        self.m_features.setPlaceholderText("One per line, e.g.\nbattery_life: 40 hours\nnoise_cancellation: true")
        self.m_features.setFixedHeight(85)
        self.m_specs = QPlainTextEdit()
        self.m_specs.setPlaceholderText("One per line, e.g.\nweight: 250g\nbluetooth: 5.3")
        self.m_specs.setFixedHeight(85)
        r4.addLayout(self._labeled("Features (key: value)", self.m_features))
        r4.addLayout(self._labeled("Specifications (key: value)", self.m_specs))
        form.addLayout(r4)

        self.m_notes = QPlainTextEdit()
        self.m_notes.setPlaceholderText("Additional notes...")
        self.m_notes.setFixedHeight(55)
        form.addLayout(self._labeled("Additional Notes", self.m_notes))

        scroll.setWidget(host)
        outer.addWidget(scroll, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_review = QPushButton("Proceed to Review")
        btn_review.setObjectName("PrimaryButton")
        btn_review.clicked.connect(self._open_review_from_manual)
        btn_row.addWidget(btn_review)
        outer.addLayout(btn_row)
        return tab

    # ------------------------------------------------------------------
    # Review View (editable with provenance badges)
    # ------------------------------------------------------------------
    def _build_review_view(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        # Top header bar
        hdr = QFrame()
        hdr.setObjectName("Card")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 12, 16, 12)
        hl.setSpacing(10)

        self.review_title = QLabel("Product Review — Verify Before Saving")
        self.review_title.setObjectName("SectionTitle")
        hl.addWidget(self.review_title)
        hl.addStretch()

        for key in ("webpage", "image", "manual", "missing"):
            hl.addWidget(SourceBadge(key))

        outer.addWidget(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        form = QVBoxLayout(host)
        form.setContentsMargins(4, 4, 4, 4)
        form.setSpacing(10)

        self._review_badges: dict[str, SourceBadge] = {}

        # Product ID + Name + Category
        r0 = QHBoxLayout()
        self.r_product_id = QLineEdit()
        self.r_product_id.setPlaceholderText("Auto e.g. P002")
        self.r_name = QLineEdit()
        self.r_category = QLineEdit()
        r0.addLayout(self._review_field("product_id", "Product ID *", self.r_product_id, show_badge=False))
        r0.addLayout(self._review_field("name", "Product Name *", self.r_name))
        r0.addLayout(self._review_field("category", "Category *", self.r_category))
        form.addLayout(r0)

        # Brand, Price, Currency
        r1 = QHBoxLayout()
        self.r_brand = QLineEdit()
        self.r_price = QDoubleSpinBox()
        self.r_price.setRange(0.0, 1_000_000.0)
        self.r_price.setDecimals(2)
        self.r_currency = QComboBox()
        self.r_currency.setEditable(True)
        self.r_currency.addItems(["USD", "EUR", "GBP", "JPY", "INR", "CAD", "AUD"])
        r1.addLayout(self._review_field("brand", "Brand", self.r_brand))
        r1.addLayout(self._review_field("price", "Price *", self.r_price))
        r1.addLayout(self._review_field("currency", "Currency *", self.r_currency))
        form.addLayout(r1)

        # Material, Durability, Warranty
        r2 = QHBoxLayout()
        self.r_material = QLineEdit()
        self.r_durability = QLineEdit()
        self.r_warranty = QLineEdit()
        r2.addLayout(self._review_field("material", "Material", self.r_material))
        r2.addLayout(self._review_field("durability", "Durability", self.r_durability))
        r2.addLayout(self._review_field("warranty", "Warranty Period", self.r_warranty))
        form.addLayout(r2)

        self.r_description = QPlainTextEdit()
        self.r_description.setFixedHeight(75)
        form.addLayout(self._review_field("description", "Product Description", self.r_description))

        self.r_quality = QPlainTextEdit()
        self.r_quality.setFixedHeight(60)
        form.addLayout(self._review_field("quality_description", "Quality Description", self.r_quality))

        r3 = QHBoxLayout()
        self.r_features = QPlainTextEdit()
        self.r_features.setFixedHeight(85)
        self.r_specs = QPlainTextEdit()
        self.r_specs.setFixedHeight(85)
        r3.addLayout(self._review_field("features", "Features (key: value)", self.r_features))
        r3.addLayout(self._review_field("specifications", "Specifications (key: value)", self.r_specs))
        form.addLayout(r3)

        self.r_audience = QLineEdit()
        form.addLayout(self._review_field("target_audience", "Target Audience (comma-separated)", self.r_audience))

        self.r_notes = QPlainTextEdit()
        self.r_notes.setFixedHeight(55)
        form.addLayout(self._review_field("notes", "Additional Notes", self.r_notes))

        # Attached images preview strip in review
        img_box = QFrame()
        img_box.setObjectName("SubCard")
        ibl = QVBoxLayout(img_box)
        ibl.setContentsMargins(12, 10, 12, 10)
        img_hdr = QHBoxLayout()
        img_hdr.addWidget(QLabel("Product Images (persisted on save)"))
        img_hdr.addStretch()
        btn_add_more = QPushButton("+ Add Image")
        btn_add_more.clicked.connect(self._on_upload_images)
        img_hdr.addWidget(btn_add_more)
        ibl.addLayout(img_hdr)

        self.review_img_layout = QHBoxLayout()
        self.review_img_layout.setSpacing(10)
        ibl.addLayout(self.review_img_layout)
        form.addWidget(img_box)

        scroll.setWidget(host)
        outer.addWidget(scroll, stretch=1)

        # Action buttons
        footer = QHBoxLayout()
        btn_back = QPushButton("Back to Input")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        footer.addWidget(btn_back)
        footer.addStretch()

        btn_reset = QPushButton("Discard Draft")
        btn_reset.clicked.connect(self.reset_draft)
        footer.addWidget(btn_reset)

        self.btn_confirm_save = QPushButton("Confirm & Save Product")
        self.btn_confirm_save.setObjectName("SuccessButton")
        self.btn_confirm_save.clicked.connect(self._on_confirm_save)
        footer.addWidget(self.btn_confirm_save)
        outer.addLayout(footer)

        # Mark manual edits cleanly when user types in review fields
        self.r_name.textEdited.connect(lambda: self._mark_source("name", "manual"))
        self.r_category.textEdited.connect(lambda: self._mark_source("category", "manual"))
        self.r_brand.textEdited.connect(lambda: self._mark_source("brand", "manual"))
        self.r_price.valueChanged.connect(self._on_review_price_changed)
        self.r_material.textEdited.connect(lambda: self._mark_source("material", "manual"))
        self.r_durability.textEdited.connect(lambda: self._mark_source("durability", "manual"))
        self.r_warranty.textEdited.connect(lambda: self._mark_source("warranty", "manual"))
        self.r_audience.textEdited.connect(lambda: self._mark_source("target_audience", "manual"))

        self._loading_review = False
        return page

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _labeled(self, text: str, widget: QWidget) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px; font-weight: 600;")
        box.addWidget(lbl)
        box.addWidget(widget)
        return box

    def _review_field(self, key: str, label: str, widget: QWidget, show_badge: bool = True) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setSpacing(4)
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px; font-weight: 600;")
        row.addWidget(lbl)
        row.addStretch()
        if show_badge:
            badge = SourceBadge("missing")
            self._review_badges[key] = badge
            row.addWidget(badge)
        box.addLayout(row)
        box.addWidget(widget)
        return box

    def _mark_source(self, field: str, source: str) -> None:
        if self._loading_review:
            return
        self._draft_sources[field] = source
        badge = self._review_badges.get(field)
        if badge:
            badge.set_source(source)

    def _on_review_price_changed(self, value: float) -> None:
        if self._loading_review:
            return
        self._mark_source("price", "manual" if value > 0 else "missing")

    def _next_id(self) -> str:
        conn = connect(self.settings.db_path)
        try:
            return Repository(conn).next_product_id()
        finally:
            conn.close()

    def _populate_review(
        self,
        data: dict[str, Any],
        sources: dict[str, str],
        product_id: str | None = None,
    ) -> None:
        self._loading_review = True
        try:
            self.r_product_id.setText(product_id or self._editing_product_id or self._next_id())
            self.r_name.setText(str(data.get("name") or ""))
            self.r_category.setText(str(data.get("category") or ""))
            self.r_brand.setText(str(data.get("brand") or ""))
            price = float(data.get("price") or 0.0)
            self.r_price.setValue(max(0.0, price))
            curr = str(data.get("currency") or "USD")
            idx = self.r_currency.findText(curr)
            if idx >= 0:
                self.r_currency.setCurrentIndex(idx)
            else:
                self.r_currency.setCurrentText(curr)
            self.r_material.setText(str(data.get("material") or ""))
            self.r_durability.setText(str(data.get("durability") or ""))
            self.r_warranty.setText(str(data.get("warranty") or ""))
            self.r_description.setPlainText(str(data.get("description") or ""))
            self.r_quality.setPlainText(str(data.get("quality_description") or ""))
            feats = data.get("features") or {}
            self.r_features.setPlainText(_dict_to_lines(feats) if isinstance(feats, dict) else str(feats))
            specs = data.get("specifications") or {}
            self.r_specs.setPlainText(_dict_to_lines(specs) if isinstance(specs, dict) else str(specs))
            aud = data.get("target_audience") or []
            self.r_audience.setText(", ".join(aud) if isinstance(aud, list) else str(aud))
            self.r_notes.setPlainText(str(data.get("notes") or ""))

            # Compute provenance badges
            self._draft_sources = dict(sources)
            checks = {
                "name": bool(self.r_name.text().strip()),
                "category": bool(self.r_category.text().strip()),
                "brand": bool(self.r_brand.text().strip()),
                "price": self.r_price.value() > 0,
                "currency": bool(self.r_currency.currentText().strip()),
                "material": bool(self.r_material.text().strip()),
                "durability": bool(self.r_durability.text().strip()),
                "warranty": bool(self.r_warranty.text().strip()),
                "description": bool(self.r_description.toPlainText().strip()),
                "quality_description": bool(self.r_quality.toPlainText().strip()),
                "features": bool(self.r_features.toPlainText().strip()),
                "specifications": bool(self.r_specs.toPlainText().strip()),
                "target_audience": bool(self.r_audience.text().strip()),
                "notes": bool(self.r_notes.toPlainText().strip()),
            }
            for key, present in checks.items():
                src = self._draft_sources.get(key, "manual" if present else "missing")
                if not present:
                    src = "missing"
                self._draft_sources[key] = src
                if key in self._review_badges:
                    self._review_badges[key].set_source(src)

            self._render_image_strips()
        finally:
            self._loading_review = False

    def _render_image_strips(self) -> None:
        # Clear images tab strip
        while self.img_strip_layout.count():
            item = self.img_strip_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Clear review strip
        while self.review_img_layout.count():
            item = self.review_img_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for path_str in self._draft_images:
            resolved = resolve_image_path(path_str, self.settings.data_dir)
            c1 = ImageCard(path_str, resolved_path=resolved, thumb_size=128, removable=True)
            c1.removed.connect(self._remove_draft_image)
            self.img_strip_layout.addWidget(c1)

            c2 = ImageCard(path_str, resolved_path=resolved, thumb_size=104, removable=True)
            c2.removed.connect(self._remove_draft_image)
            self.review_img_layout.addWidget(c2)

        self.img_strip_layout.addStretch()
        self.review_img_layout.addStretch()
        self.btn_analyze_images.setEnabled(bool(self._draft_images))
        if self._draft_images:
            self.img_status_label.setText(f"{len(self._draft_images)} image(s) ready for review/analysis.")
        else:
            self.img_status_label.setText("No images uploaded yet.")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _on_extract_url(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self.url_status_label.setText("Please enter a product URL first.")
            return
        self.btn_extract.setEnabled(False)
        self.btn_url_review.setEnabled(False)
        self.url_status_banner.setObjectName("InfoBanner")
        self.url_status_banner.style().unpolish(self.url_status_banner)
        self.url_status_banner.style().polish(self.url_status_banner)
        self.url_status_label.setText("Fetching public webpage metadata in the background...")

        self._url_worker = UrlExtractWorker(url, timeout_s=min(self.settings.request_timeout_s, 15), parent=self)
        self._url_worker.finished_extraction.connect(self._on_url_extracted)
        self._url_worker.start()

    def _on_url_extracted(self, result, img_payload) -> None:
        self.btn_extract.setEnabled(True)
        if not result.ok:
            self.url_status_banner.setObjectName("ErrorBanner")
            self.url_status_banner.style().unpolish(self.url_status_banner)
            self.url_status_banner.style().polish(self.url_status_banner)
            self.url_status_label.setText(result.error)
            self.url_summary_label.setText("Extraction could not complete. Try another URL or use Manual Entry.")
            return

        self._draft_source_url = result.source_url
        self._url_image_bytes = img_payload
        self.url_status_banner.setObjectName("SuccessBanner")
        self.url_status_banner.style().unpolish(self.url_status_banner)
        self.url_status_banner.style().polish(self.url_status_banner)
        msg = "Successfully extracted available product metadata."
        if result.warnings:
            msg += " Warnings: " + " | ".join(result.warnings)
        self.url_status_label.setText(msg)

        # Preview image
        if img_payload:
            pm = load_pixmap_from_bytes(img_payload[0], 170, 170)
            if pm:
                self.url_img_preview.setPixmap(pm)
            else:
                self.url_img_preview.setText("Could not decode\nimage preview")
        elif result.image_url:
            self.url_img_preview.setText("Image URL found\n(preview unavailable)")
        else:
            self.url_img_preview.setText("No image found\non webpage")

        lines = [f"<b>{k.replace('_', ' ').title()}:</b> {v}" for k, v in result.fields.items()]
        if result.image_url:
            lines.append(f"<b>Image URL:</b> {result.image_url}")
        self.url_summary_label.setText("<br>".join(lines) or "No fields found.")

        self._editing_product_id = None
        self.review_title.setText("Product Review — Extracted from Webpage (Verify Before Saving)")
        self._populate_review(result.fields, result.field_sources)
        self.btn_url_review.setEnabled(True)

    def _on_upload_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Product Images",
            "",
            "Images (*.png *.jpg *.jpeg *.webp)",
        )
        if not files:
            return
        added = 0
        for f in files:
            if not is_allowed_image(f):
                continue
            if f not in self._draft_images:
                self._draft_images.append(f)
                added += 1
        self._render_image_strips()
        if added == 0:
            self.img_status_label.setText("No new valid images (PNG, JPG, JPEG, WEBP) were added.")

    def _remove_draft_image(self, path_str: str) -> None:
        self._draft_images = [p for p in self._draft_images if p != path_str]
        self._render_image_strips()

    def _clear_draft_images(self) -> None:
        self._draft_images.clear()
        self._render_image_strips()

    def _on_analyze_images(self) -> None:
        if not self._draft_images:
            return
        self.btn_analyze_images.setEnabled(False)
        self.img_status_label.setText("Analyzing visible product characteristics with Gemini...")
        resolved_paths = [str(resolve_image_path(p, self.settings.data_dir)) for p in self._draft_images]
        self._img_worker = ImageAnalysisWorker(resolved_paths, self.settings, parent=self)
        self._img_worker.finished_analysis.connect(self._on_images_analyzed)
        self._img_worker.start()

    def _on_images_analyzed(self, result) -> None:
        self.btn_analyze_images.setEnabled(bool(self._draft_images))
        if not result.ok:
            self.img_status_label.setText(f"Gemini analysis unavailable: {result.error}")
            QMessageBox.warning(self, "Image Analysis", result.error)
            return

        msg = "Visible characteristics identified from image(s). Review before saving."
        if result.warnings:
            msg += " " + result.warnings[0]
        self.img_status_label.setText(msg)
        self._editing_product_id = None
        self.review_title.setText("Product Review — Identified from Image (Verify Before Saving)")
        self._populate_review(result.fields, result.field_sources)
        self.stack.setCurrentIndex(1)

    def _open_review_from_images(self) -> None:
        self._editing_product_id = None
        self.review_title.setText("Product Review — Complete Missing Details Before Saving")
        self._populate_review({}, {})
        self.stack.setCurrentIndex(1)

    def _open_review_from_manual(self) -> None:
        data = {
            "name": self.m_name.text().strip(),
            "category": self.m_category.text().strip(),
            "brand": self.m_brand.text().strip(),
            "price": self.m_price.value(),
            "currency": self.m_currency.currentText().strip(),
            "warranty": self.m_warranty.text().strip(),
            "material": self.m_material.text().strip(),
            "durability": self.m_durability.text().strip(),
            "target_audience": [x.strip() for x in self.m_audience.text().split(",") if x.strip()],
            "description": self.m_description.toPlainText().strip(),
            "quality_description": self.m_quality.toPlainText().strip(),
            "features": _lines_to_dict(self.m_features.toPlainText()),
            "specifications": _lines_to_dict(self.m_specs.toPlainText()),
            "notes": self.m_notes.toPlainText().strip(),
        }
        sources = {k: ("manual" if v else "missing") for k, v in data.items()}
        self._editing_product_id = None
        self.review_title.setText("Product Review — Manual Entry (Verify Before Saving)")
        self._populate_review(data, sources)
        self.stack.setCurrentIndex(1)

    def load_product_for_edit(self, product: Product) -> None:
        """Open an existing product directly in the review/edit screen."""
        self._editing_product_id = product.product_id
        self._draft_images = list(product.image_paths)
        self._draft_source_url = product.source_url
        self._url_image_bytes = None
        data = product.model_dump()
        self.review_title.setText(f"Edit Product — {product.name} ({product.product_id})")
        self._populate_review(data, product.field_sources, product_id=product.product_id)
        self.stack.setCurrentIndex(1)

    def _on_confirm_save(self) -> None:
        pid = self.r_product_id.text().strip()
        name = self.r_name.text().strip()
        category = self.r_category.text().strip()
        price = self.r_price.value()
        currency = self.r_currency.currentText().strip().upper()

        errors = []
        if not pid:
            errors.append("Product ID is required (e.g. P002).")
        if not name:
            errors.append("Product name is required.")
        if not category:
            errors.append("Category is required.")
        if price <= 0:
            errors.append("Price must be greater than 0.")
        if len(currency) != 3 or not currency.isalpha():
            errors.append("Currency must be a 3-letter ISO code (e.g. USD).")
        if errors:
            QMessageBox.warning(self, "Validation Error", "\n".join(errors))
            return

        # Persist images safely into data/product_images/<pid>/
        stored_paths: list[str] = []
        for path_str in self._draft_images:
            resolved = resolve_image_path(path_str, self.settings.data_dir)
            img_root = (self.settings.data_dir / "product_images").resolve()
            try:
                resolved.relative_to(img_root)
                stored_paths.append(str(resolved.relative_to(self.settings.data_dir)).replace("\\", "/"))
                continue
            except ValueError:
                pass
            if resolved.exists() and is_allowed_image(resolved):
                try:
                    rel = save_uploaded_image(resolved, self.settings.data_dir, pid)
                    stored_paths.append(rel)
                except Exception as exc:
                    QMessageBox.warning(self, "Image Save Warning", f"Could not save image {resolved.name}: {exc}")

        if self._url_image_bytes is not None:
            raw_bytes, ext = self._url_image_bytes
            try:
                rel = save_image_bytes(raw_bytes, ext, self.settings.data_dir, pid)
                stored_paths.append(rel)
            except Exception as exc:
                QMessageBox.warning(self, "Image Save Warning", f"Could not persist downloaded image: {exc}")

        try:
            product = Product(
                product_id=pid,
                name=name,
                category=category,
                price=price,
                currency=currency,
                brand=self.r_brand.text().strip(),
                material=self.r_material.text().strip(),
                durability=self.r_durability.text().strip(),
                warranty=self.r_warranty.text().strip(),
                description=self.r_description.toPlainText().strip(),
                quality_description=self.r_quality.toPlainText().strip(),
                features=_lines_to_dict(self.r_features.toPlainText()),
                specifications=_lines_to_dict(self.r_specs.toPlainText()),
                target_audience=[x.strip() for x in self.r_audience.text().split(",") if x.strip()],
                notes=self.r_notes.toPlainText().strip(),
                image_paths=stored_paths,
                source_url=self._draft_source_url,
                field_sources=dict(self._draft_sources),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Invalid Product Data", str(exc))
            return

        conn = connect(self.settings.db_path)
        try:
            Repository(conn).upsert_product(product)
        except Exception as exc:
            QMessageBox.critical(self, "Database Error", f"Failed to save product:\n{exc}")
            return
        finally:
            conn.close()

        QMessageBox.information(
            self,
            "Product Saved",
            f"Saved '{product.name}' ({product.product_id}) at {product.price:g} {product.currency}.",
        )
        saved_id = product.product_id
        self.reset_draft()
        self.product_saved.emit(saved_id)

    def reset_draft(self) -> None:
        self._draft_images.clear()
        self._url_image_bytes = None
        self._draft_source_url = ""
        self._draft_sources.clear()
        self._editing_product_id = None
        self.url_input.clear()
        self.url_status_label.setText("Enter a public URL above to begin.")
        self.url_summary_label.setText("No product extracted yet.")
        self.url_img_preview.clear()
        self.url_img_preview.setText("Image preview\nwill appear here")
        self.btn_url_review.setEnabled(False)
        for w in (
            self.m_name, self.m_category, self.m_brand, self.m_warranty,
            self.m_material, self.m_durability, self.m_audience,
        ):
            w.clear()
        for w in (self.m_description, self.m_quality, self.m_features, self.m_specs, self.m_notes):
            w.clear()
        self._render_image_strips()
        self.stack.setCurrentIndex(0)

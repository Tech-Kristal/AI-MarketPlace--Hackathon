from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from gui.theme import COLORS


class SettingsPage(QWidget):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # Security banner
        sec = QFrame()
        sec.setObjectName("InfoBanner")
        sl = QVBoxLayout(sec)
        sl.setContentsMargins(14, 10, 14, 10)
        lbl = QLabel(
            "Security Notice: API keys are loaded strictly from your local .env file or environment variables "
            "and are never displayed, logged, or stored in the SQLite database."
        )
        lbl.setWordWrap(True)
        sl.addWidget(lbl)
        root.addWidget(sec)

        card = QFrame()
        card.setObjectName("Card")
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 18, 20, 18)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(14)

        title = QLabel("Runtime Configuration")
        title.setObjectName("SectionTitle")
        grid.addWidget(title, 0, 0, 1, 2)

        key_status = (
            "Configured (hidden for security)"
            if self.settings.gemini_api_key
            else "Not configured — add GEMINI_API_KEY to .env"
        )
        key_color = COLORS["accept"] if self.settings.gemini_api_key else COLORS["conditional"]

        rows = [
            ("Gemini API Key Status", key_status, key_color),
            ("Gemini Model", self.settings.gemini_model, COLORS["text_primary"]),
            ("Batch Size", str(self.settings.batch_size), COLORS["text_primary"]),
            ("Max Worker Threads", str(self.settings.max_workers), COLORS["text_primary"]),
            ("Max Retries", str(self.settings.max_retries), COLORS["text_primary"]),
            ("Request Timeout", f"{self.settings.request_timeout_s} seconds", COLORS["text_primary"]),
            ("SQLite Database Path", str(self.settings.db_path), COLORS["info"]),
            ("Data Directory", str(self.settings.data_dir), COLORS["info"]),
            ("Product Images Storage", str(self.settings.data_dir / "product_images"), COLORS["info"]),
            ("Exports Folder", str(self.settings.data_dir / "exports"), COLORS["info"]),
        ]

        for idx, (name, value, color) in enumerate(rows, start=1):
            k_lbl = QLabel(name)
            k_lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-weight: 600;")
            v_lbl = QLabel(value)
            v_lbl.setStyleSheet(f"color: {color};")
            v_lbl.setWordWrap(True)
            grid.addWidget(k_lbl, idx, 0)
            grid.addWidget(v_lbl, idx, 1)

        grid.setColumnStretch(1, 1)
        root.addWidget(card)
        root.addStretch()

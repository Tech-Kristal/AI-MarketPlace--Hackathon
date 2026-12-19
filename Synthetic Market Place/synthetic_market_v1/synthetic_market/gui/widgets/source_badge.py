from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from gui.theme import COLORS

SOURCE_META = {
    "webpage": ("Extracted from webpage", COLORS["info_soft"], COLORS["info_border"], COLORS["info"]),
    "image": ("Identified from image", "#211C2E", "#463969", COLORS["violet"]),
    "manual": ("Entered manually", COLORS["accent_soft"], COLORS["accent_border"], COLORS["accent"]),
    "missing": ("Missing information", COLORS["warning_soft"], COLORS["warning_border"], COLORS["conditional"]),
}


class SourceBadge(QLabel):
    def __init__(self, source: str = "missing", parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(20)
        self.set_source(source)

    def set_source(self, source: str) -> None:
        key = source if source in SOURCE_META else "missing"
        label, bg, border, fg = SOURCE_META[key]
        self.setText(label)
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border};"
            "border-radius: 4px; padding: 0px 7px; font-size: 10px; font-weight: 600;"
        )

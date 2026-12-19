from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from gui.theme import COLORS

SOURCE_META = {
    "webpage": ("Webpage", COLORS["info_soft"], COLORS["info_border"], COLORS["info"]),
    "image": ("Image", COLORS["info_soft"], COLORS["info_border"], COLORS["info"]),
    "manual": ("Manual", COLORS["bg_elevated"], COLORS["border_strong"], COLORS["text_secondary"]),
    "missing": ("Missing", COLORS["warning_soft"], COLORS["warning_border"], COLORS["conditional"]),
}


class SourceBadge(QLabel):
    def __init__(self, source: str = "missing", parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(19)
        self.set_source(source)

    def set_source(self, source: str) -> None:
        key = source if source in SOURCE_META else "missing"
        label, bg, border, fg = SOURCE_META[key]
        self.setText(label)
        self.setToolTip(
            {
                "webpage": "Extracted from webpage",
                "image": "Identified from image",
                "manual": "Entered manually",
                "missing": "Missing information",
            }[key]
        )
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border};"
            "border-radius: 4px; padding: 1px 7px; font-size: 11px; font-weight: 500;"
        )

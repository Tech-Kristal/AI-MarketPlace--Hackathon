from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from gui.theme import COLORS, FONTS


def _value_css(color: str) -> str:
    return (
        f"color: {color}; font-family: {FONTS['mono']}; "
        "font-size: 25px; font-weight: 650; background: transparent;"
    )


class KpiCard(QFrame):
    """Compact metric tile shared by the dashboard and analysis pages."""

    def __init__(
        self,
        title: str,
        value: str = "—",
        subtitle: str = "",
        accent_color: str = COLORS["text_primary"],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Stat")
        self.setMinimumWidth(148)
        self.setMinimumHeight(104)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(3)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: 11.5px; "
            "font-weight: 600; background: transparent;"
        )

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(_value_css(accent_color))
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet(
            f"color: {COLORS['text_muted']}; font-size: 10.5px; background: transparent;"
        )
        self.subtitle_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)
        layout.addStretch(1)
        self.subtitle_label.setVisible(bool(subtitle))
        self._color = accent_color

    def set_value(self, value: str, subtitle: str | None = None, color: str | None = None) -> None:
        self.value_label.setText(value)
        if color:
            self._color = color
        self.value_label.setStyleSheet(_value_css(self._color))
        if subtitle is not None:
            self.subtitle_label.setText(subtitle)
            self.subtitle_label.setVisible(bool(subtitle))

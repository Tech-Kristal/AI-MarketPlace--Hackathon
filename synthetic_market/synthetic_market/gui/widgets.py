from __future__ import annotations

from typing import Any, Iterable, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import theme


class StatCard(QFrame):
    def __init__(self, label: str, value: str = "–", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        self._value = QLabel(value)
        self._value.setObjectName("cardValue")
        self._label = QLabel(label)
        self._label.setObjectName("cardLabel")
        layout.addWidget(self._value)
        layout.addWidget(self._label)

    def set_value(self, value: str) -> None:
        self._value.setText(value)


class BarChart(QWidget):
    """Simple labelled vertical bar chart drawn with QPainter."""

    def __init__(self, parent: Optional[QWidget] = None, height: int = 180) -> None:
        super().__init__(parent)
        self._bars: list[tuple[str, float, str]] = []
        self._suffix = ""
        self.setMinimumHeight(height)

    def set_data(self, bars: Sequence[tuple[str, float, str]], suffix: str = "") -> None:
        """bars: (label, value, hex colour)."""
        self._bars = list(bars)
        self._suffix = suffix
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.PANEL))
        if not self._bars:
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(self.rect(), Qt.AlignCenter, "No data yet")
            painter.end()
            return

        margin_bottom, margin_top, margin_side = 30, 26, 12
        area_w = self.width() - 2 * margin_side
        area_h = self.height() - margin_bottom - margin_top
        peak = max((v for _, v, _ in self._bars), default=0) or 1
        slot = area_w / len(self._bars)
        bar_w = max(6, min(70, slot * 0.6))
        font = QFont(painter.font())
        font.setPointSize(max(8, font.pointSize() - 1))
        painter.setFont(font)

        for i, (label, value, colour) in enumerate(self._bars):
            x = margin_side + i * slot + (slot - bar_w) / 2
            h = area_h * (value / peak)
            y = margin_top + area_h - h
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(colour))
            painter.drawRoundedRect(int(x), int(y), int(bar_w), int(h), 4, 4)
            painter.setPen(QColor(theme.TEXT))
            value_text = f"{value:g}{self._suffix}"
            painter.drawText(int(x - 10), int(y - 18), int(bar_w + 20), 16, Qt.AlignCenter, value_text)
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(int(x - 10), self.height() - margin_bottom + 4, int(bar_w + 20), 22,
                             Qt.AlignCenter, label)
        painter.end()


def make_table(headers: Sequence[str], stretch_last: bool = True) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(list(headers))
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(stretch_last)
    table.setSortingEnabled(False)
    return table


def fill_table(table: QTableWidget, rows: Iterable[Sequence[Any]],
               colours: Optional[dict[tuple[int, int], str]] = None) -> None:
    """Replace table contents. Values are shown as text; numbers align right."""
    rows = list(rows)
    table.setRowCount(0)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if value is None:
                text = "–"
            elif isinstance(value, float):
                text = f"{value:,.2f}"
            else:
                text = str(value)
            item = QTableWidgetItem(text)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if colours and (r, c) in colours:
                item.setForeground(QColor(colours[(r, c)]))
            table.setItem(r, c, item)


def section_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


def subtle_label(text: str, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName("subtle")
    label.setWordWrap(wrap)
    return label


def page_header(title: str, subtitle: str = "") -> QVBoxLayout:
    layout = QVBoxLayout()
    t = QLabel(title)
    t.setObjectName("pageTitle")
    layout.addWidget(t)
    if subtitle:
        layout.addWidget(subtle_label(subtitle))
    return layout


def show_error(parent: QWidget, message: str, title: str = "Synthetic Market") -> None:
    QMessageBox.warning(parent, title, message)


def show_info(parent: QWidget, message: str, title: str = "Synthetic Market") -> None:
    QMessageBox.information(parent, title, message)


def confirm(parent: QWidget, message: str, title: str = "Confirm") -> bool:
    return QMessageBox.question(parent, title, message) == QMessageBox.Yes


def validation_message(exc: Exception) -> str:
    """Turn a Pydantic ValidationError into one readable sentence."""
    errors = getattr(exc, "errors", None)
    if not callable(errors) or not errors():
        return str(exc)
    first = errors()[0]
    loc = first.get("loc") or ("value",)
    field = str(loc[0]).replace("_", " ").capitalize()
    return f"{field}: {first.get('msg', 'invalid value')}."


def set_combo(combo, items: Sequence[tuple[str, Any]], keep: Any = None) -> None:
    """Refill a combo box with (label, data) pairs, keeping the previous selection when possible."""
    combo.blockSignals(True)
    combo.clear()
    for label, data in items:
        combo.addItem(label, data)
    if keep is not None:
        idx = combo.findData(keep)
        if idx >= 0:
            combo.setCurrentIndex(idx)
    combo.blockSignals(False)


def row_id(table: QTableWidget, row: int, column: int = 0) -> Optional[str]:
    item = table.item(row, column)
    return item.data(Qt.UserRole) if item else None


def tag_row_ids(table: QTableWidget, ids: Sequence[Any]) -> None:
    for r, value in enumerate(ids):
        item = table.item(r, 0)
        if item is not None:
            item.setData(Qt.UserRole, value)


def pct(value: Optional[float]) -> str:
    return "–" if value is None else f"{value:.1f}%"


def fmt_money(value: Optional[float]) -> str:
    return "–" if value is None else f"{value:,.2f}"

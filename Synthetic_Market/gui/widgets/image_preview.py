from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout

from gui.theme import COLORS


def load_safe_pixmap(path: str | Path | None, width: int, height: int) -> QPixmap | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    pm = QPixmap(str(p))
    if pm.isNull():
        return None
    return pm.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def load_pixmap_from_bytes(data: bytes | None, width: int, height: int) -> QPixmap | None:
    if not data:
        return None
    pm = QPixmap()
    if not pm.loadFromData(data):
        return None
    return pm.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class ImageCard(QFrame):
    """Thumbnail card with optional remove button."""

    removed = Signal(str)

    def __init__(
        self,
        image_path: str,
        resolved_path: str | Path | None = None,
        thumb_size: int = 120,
        removable: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.image_path = image_path
        self.setObjectName("SubCard")
        self.setFixedWidth(thumb_size + 16)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.preview = QLabel()
        self.preview.setFixedSize(thumb_size, thumb_size)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet(
            f"background-color: {COLORS['bg_input']}; border: 1px dashed {COLORS['border_strong']};"
            f"border-radius: 5px; color: {COLORS['text_muted']}; font-size: 11px;"
        )

        pm = load_safe_pixmap(resolved_path or image_path, thumb_size - 6, thumb_size - 6)
        if pm is not None:
            self.preview.setPixmap(pm)
        else:
            self.preview.setText("Image\nmissing")

        layout.addWidget(self.preview, alignment=Qt.AlignmentFlag.AlignCenter)

        name_lbl = QLabel(Path(image_path).name)
        name_lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 10.5px;")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setMaximumWidth(thumb_size)
        name_lbl.setToolTip(image_path)
        layout.addWidget(name_lbl)

        if removable:
            btn = QPushButton("Remove")
            btn.setObjectName("DangerButton")
            btn.setFixedHeight(24)
            btn.clicked.connect(lambda: self.removed.emit(self.image_path))
            layout.addWidget(btn)

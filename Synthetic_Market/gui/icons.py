"""Small, consistent SVG icons for the Synthetic Market desktop UI.

All navigation icons use the same 24px outline grid and stroke treatment.  The
public helpers and their call signatures are intentionally unchanged so the
rest of the GUI does not need to be modified.
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Lucide-inspired, original path definitions (24 x 24 viewBox).
# Keep paths unfilled so they remain crisp and legible at small UI sizes.
_SVG_PATHS: dict[str, str] = {
    "logo": (
        '<path d="M4 20.5h16" />'
        '<path d="M6.5 18V11.5" />'
        '<path d="M12 18V7.5" />'
        '<path d="M17.5 18V4.5" />'
    ),
    "dashboard": (
        '<rect x="3.5" y="3.5" width="7.5" height="7.5" rx="1.5" />'
        '<rect x="13" y="3.5" width="7.5" height="7.5" rx="1.5" />'
        '<rect x="3.5" y="13" width="7.5" height="7.5" rx="1.5" />'
        '<rect x="13" y="13" width="7.5" height="7.5" rx="1.5" />'
    ),
    "products": (
        '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z" />'
        '<path d="m4.3 7.7 7.7 4.4 7.7-4.4" />'
        '<path d="M12 12.1V21" />'
    ),
    "plus": (
        '<path d="M12 5v14" />'
        '<path d="M5 12h14" />'
    ),
    "simulations": (
        '<circle cx="12" cy="12" r="9" />'
        '<path d="m10 8.5 6 3.5-6 3.5v-7Z" />'
    ),
    "results": (
        '<path d="M4 19.5V5" />'
        '<path d="M4 19.5h16" />'
        '<path d="M7.5 15.5v-3" />'
        '<path d="M12 15.5V8.5" />'
        '<path d="M16.5 15.5v-5" />'
    ),
    "pricing": (
        '<path d="M3.5 18.5h17" />'
        '<path d="m5 15 4.2-4.2 3.2 2.7 6.6-7" />'
        '<path d="M15.5 6.5H19v3.5" />'
    ),
    "population": (
        '<circle cx="9" cy="8" r="3" />'
        '<path d="M3.5 19v-1.2A4.8 4.8 0 0 1 8.3 13h1.4a4.8 4.8 0 0 1 4.8 4.8V19" />'
        '<path d="M16 5.5a3 3 0 0 1 0 5.8" />'
        '<path d="M17 13.5a4.5 4.5 0 0 1 3.5 4.4V19" />'
    ),
    "settings": (
        '<path d="M4 6h16" />'
        '<circle cx="9" cy="6" r="2" />'
        '<path d="M4 12h16" />'
        '<circle cx="15" cy="12" r="2" />'
        '<path d="M4 18h16" />'
        '<circle cx="11" cy="18" r="2" />'
    ),
}


def render_svg_pixmap(name: str, color: str = "#7B8794", size: int = 18) -> QPixmap:
    """Render a named vector icon to a transparent, antialiased pixmap."""
    body = _SVG_PATHS.get(name, _SVG_PATHS["dashboard"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'width="24" height="24" fill="none" '
        f'stroke="{color}" stroke-width="1.7" '
        'stroke-linecap="round" stroke-linejoin="round">'
        f'{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def make_icon(
    name: str,
    color: str = "#7B8794",
    active_color: str = "#315F82",
    size: int = 18,
) -> QIcon:
    """Create a QIcon with consistent normal, hover, and selected artwork."""
    icon = QIcon()
    icon.addPixmap(
        render_svg_pixmap(name, color, size),
        QIcon.Mode.Normal,
        QIcon.State.Off,
    )
    icon.addPixmap(
        render_svg_pixmap(name, active_color, size),
        QIcon.Mode.Active,
        QIcon.State.Off,
    )
    icon.addPixmap(
        render_svg_pixmap(name, active_color, size),
        QIcon.Mode.Normal,
        QIcon.State.On,
    )
    icon.addPixmap(
        render_svg_pixmap(name, color, size),
        QIcon.Mode.Disabled,
        QIcon.State.Off,
    )
    return icon

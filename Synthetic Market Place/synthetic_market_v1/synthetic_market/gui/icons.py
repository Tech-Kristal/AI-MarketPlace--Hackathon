from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVG_PATHS: dict[str, str] = {
    "logo": (
        '<rect x="3" y="13" width="4" height="8" rx="1" fill="{color}"/>'
        '<rect x="10" y="8" width="4" height="13" rx="1" fill="{color}"/>'
        '<rect x="17" y="4" width="4" height="17" rx="1" fill="{color}"/>'
    ),
    "dashboard": (
        '<rect x="3" y="3" width="7" height="7" rx="1.5"/>'
        '<rect x="14" y="3" width="7" height="7" rx="1.5"/>'
        '<rect x="3" y="14" width="7" height="7" rx="1.5"/>'
        '<rect x="14" y="14" width="7" height="7" rx="1.5"/>'
    ),
    "products": (
        '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8'
        'a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/>'
        '<path d="m3.3 7 8.7 5 8.7-5"/>'
        '<path d="M12 22V12"/>'
    ),
    "plus": (
        '<path d="M12 5v14"/>'
        '<path d="M5 12h14"/>'
    ),
    "simulations": (
        '<polygon points="6 4 20 12 6 20 6 4"/>'
    ),
    "results": (
        '<path d="M3 3v18h18"/>'
        '<path d="M7 16v-4"/>'
        '<path d="M12 16V8"/>'
        '<path d="M17 16v-6"/>'
    ),
    "pricing": (
        '<path d="M3 17l6-6 4 4 8-8"/>'
        '<path d="M17 7h4v4"/>'
    ),
    "population": (
        '<circle cx="9" cy="8" r="3"/>'
        '<path d="M3 20v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/>'
        '<circle cx="17" cy="9" r="2.5"/>'
        '<path d="M21 20v-1.5a3.5 3.5 0 0 0-3-3.46"/>'
    ),
    "settings": (
        '<circle cx="12" cy="12" r="3"/>'
        '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06'
        'a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09'
        'A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06'
        'a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09'
        'A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06'
        'a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09'
        'a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06'
        'a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1.02 1.51 1H21a2 2 0 1 1 0 4h-.09'
        'a1.65 1.65 0 0 0-1.51 1Z"/>'
    ),
}


def render_svg_pixmap(name: str, color: str = "#929BAA", size: int = 18) -> QPixmap:
    body = _SVG_PATHS.get(name, _SVG_PATHS["dashboard"]).replace("{color}", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size, size))
    pm.fill(0)
    painter = QPainter(pm)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pm


def make_icon(name: str, color: str = "#929BAA", active_color: str = "#E8ECF2", size: int = 16) -> QIcon:
    icon = QIcon()
    icon.addPixmap(render_svg_pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(render_svg_pixmap(name, active_color, size), QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(render_svg_pixmap(name, active_color, size), QIcon.Mode.Normal, QIcon.State.On)
    return icon

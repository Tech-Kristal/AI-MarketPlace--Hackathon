from __future__ import annotations

import matplotlib
matplotlib.use("QtAgg")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from gui.theme import COLORS


def _pick_font() -> str:
    from matplotlib import font_manager

    available = {font.name for font in font_manager.fontManager.ttflist}
    for name in ("Segoe UI", "Inter", "Helvetica Neue", "Arial", "DejaVu Sans"):
        if name in available:
            return name
    return "sans-serif"


matplotlib.rcParams["font.family"] = _pick_font()
matplotlib.rcParams["axes.unicode_minus"] = False


def style_axes(ax, title: str = "", xlabel: str = "", ylabel: str = "") -> None:
    ax.set_facecolor(COLORS["bg_surface"])
    ax.tick_params(colors=COLORS["text_muted"], labelsize=8.5, length=0, pad=6)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(COLORS["border"])
    ax.spines["bottom"].set_linewidth(0.8)
    ax.grid(axis="y", color=COLORS["grid"], linestyle="-", linewidth=0.7)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(
            title,
            color=COLORS["text_primary"],
            fontsize=10,
            fontweight="semibold",
            loc="left",
            pad=12,
        )
    if xlabel:
        ax.set_xlabel(xlabel, color=COLORS["text_muted"], fontsize=8.5, labelpad=6)
    if ylabel:
        ax.set_ylabel(ylabel, color=COLORS["text_muted"], fontsize=8.5, labelpad=6)


class DarkChartCanvas(FigureCanvas):
    """Compatibility-preserving chart widget using the current light UI palette."""

    def __init__(self, width: float = 5.0, height: float = 3.0, dpi: int = 100, parent=None) -> None:
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor=COLORS["bg_surface"])
        super().__init__(self.fig)
        if parent is not None:
            self.setParent(parent)
        self.setStyleSheet("background: transparent; border: none;")

    def clear_and_axes(self, nrows: int = 1, ncols: int = 1):
        self.fig.clear()
        self.fig.patch.set_facecolor(COLORS["bg_surface"])
        axes = self.fig.subplots(nrows, ncols)
        if nrows == 1 and ncols == 1:
            axes.set_facecolor(COLORS["bg_surface"])
        return axes

    def show_empty(self, message: str = "No data available.") -> None:
        ax = self.clear_and_axes()
        ax.axis("off")
        ax.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            color=COLORS["text_muted"],
            fontsize=10,
            transform=ax.transAxes,
        )
        self.draw()

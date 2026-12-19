from __future__ import annotations

import matplotlib
matplotlib.use("QtAgg")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from gui.theme import COLORS


def style_axes(ax, title: str = "", xlabel: str = "", ylabel: str = "") -> None:
    ax.set_facecolor(COLORS["bg_surface"])
    ax.tick_params(colors=COLORS["text_secondary"], labelsize=8.5, length=0)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color(COLORS["border"])
        ax.spines[spine].set_linewidth(0.8)
    ax.grid(axis="y", color="#242A34", linestyle="-", linewidth=0.6, alpha=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(
            title,
            color=COLORS["text_primary"],
            fontsize=10.5,
            fontweight="semibold",
            loc="left",
            pad=10,
        )
    if xlabel:
        ax.set_xlabel(xlabel, color=COLORS["text_secondary"], fontsize=8.5, labelpad=6)
    if ylabel:
        ax.set_ylabel(ylabel, color=COLORS["text_secondary"], fontsize=8.5, labelpad=6)


class DarkChartCanvas(FigureCanvas):
    def __init__(self, width: float = 5.0, height: float = 3.0, dpi: int = 100, parent=None) -> None:
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor=COLORS["bg_surface"])
        super().__init__(self.fig)
        if parent is not None:
            self.setParent(parent)

    def clear_and_axes(self, nrows: int = 1, ncols: int = 1):
        self.fig.clear()
        self.fig.patch.set_facecolor(COLORS["bg_surface"])
        return self.fig.subplots(nrows, ncols)

    def show_empty(self, message: str = "No data available.") -> None:
        ax = self.clear_and_axes()
        ax.set_facecolor(COLORS["bg_surface"])
        ax.axis("off")
        ax.text(
            0.5, 0.5, message,
            ha="center", va="center",
            color=COLORS["text_muted"], fontsize=10,
            transform=ax.transAxes,
        )
        self.draw()

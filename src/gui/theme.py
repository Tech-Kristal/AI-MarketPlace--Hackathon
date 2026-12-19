from __future__ import annotations

import tempfile
from pathlib import Path

APP_VERSION = "1.0.0"

# Neutral research-workspace palette. Blue is reserved for primary actions and
# selected navigation; result colors remain semantic (accepted / caution / rejected).
COLORS = {
    "bg_root": "#F4F6F8",
    "bg_sidebar": "#FFFFFF",
    "bg_surface": "#FFFFFF",
    "bg_elevated": "#F8FAFC",
    "bg_surface_alt": "#F8FAFC",
    "bg_input": "#FFFFFF",
    "border": "#E4E8ED",
    "border_strong": "#D3DAE2",
    "border_focus": "#7896B0",
    "text_primary": "#17212B",
    "text_secondary": "#526171",
    "text_muted": "#7B8794",
    "accent": "#315F82",
    "accent_hover": "#294F6D",
    "accent_pressed": "#203F57",
    "accent_soft": "#EDF3F7",
    "accent_border": "#D2E0E9",
    "accept": "#36765A",
    "conditional": "#A46B20",
    "warning_soft": "#FBF6EC",
    "warning_border": "#EAD9B7",
    "reject": "#AD5050",
    "error_soft": "#FBEFEF",
    "error_border": "#E8CACA",
    "info": "#426D8E",
    "info_soft": "#EFF4F8",
    "info_border": "#D1DEE8",
    # Kept as a compatibility key for page code written against the old theme.
    "violet": "#687889",
    "grid": "#EDF0F3",
}

FONTS = {
    "sans": '"Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif',
    "serif": '"Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif',
    "mono": '"Cascadia Mono", "Consolas", "SF Mono", monospace',
}

SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 20, "2xl": 24}


def _write_assets() -> dict[str, str]:
    """Write tiny SVG assets used by Qt's stylesheet engine."""
    directory = Path(tempfile.gettempdir()) / "synthetic_market_ui"
    directory.mkdir(parents=True, exist_ok=True)

    def svg(name: str, body: str, color: str) -> str:
        path = directory / f"{name}.svg"
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12" '
            'width="12" height="12" fill="none" '
            f'stroke="{color}" stroke-width="1.6" stroke-linecap="round" '
            f'stroke-linejoin="round">{body}</svg>',
            encoding="utf-8",
        )
        return path.as_posix()

    secondary = COLORS["text_secondary"]
    return {
        "down": svg("chev_down", '<path d="M2.5 4.5 6 8l3.5-3.5"/>', secondary),
        "up": svg("chev_up", '<path d="M2.5 7.5 6 4l3.5 3.5"/>', secondary),
        "check": svg("check", '<path d="M2.5 6.3 5 8.7l4.5-5"/>', "#FFFFFF"),
    }


_ASSETS = _write_assets()

STYLESHEET = f"""
* {{
    font-family: {FONTS['sans']};
    font-size: 13px;
    color: {COLORS['text_primary']};
}}

QMainWindow, QWidget#RootWidget, QWidget#MainContent {{
    background-color: {COLORS['bg_root']};
}}

/* Application frame */
QFrame#Sidebar {{
    background-color: {COLORS['bg_sidebar']};
    border-right: 1px solid {COLORS['border']};
}}

QFrame#BrandMark {{
    background-color: {COLORS['accent']};
    border: none;
    border-radius: 8px;
}}

QLabel#BrandTitle {{
    color: {COLORS['text_primary']};
    font-size: 15px;
    font-weight: 700;
}}

QLabel#BrandSubtitle {{
    color: {COLORS['text_muted']};
    font-size: 9px;
    font-weight: 600;
}}

QLabel#NavSectionLabel {{
    color: {COLORS['text_muted']};
    font-size: 10px;
    font-weight: 700;
    padding: 12px 12px 5px 12px;
}}

QPushButton#NavButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-left: 3px solid transparent;
    border-radius: 6px;
    color: {COLORS['text_secondary']};
    font-size: 12.5px;
    font-weight: 500;
    padding: 9px 11px;
    text-align: left;
    min-height: 20px;
    margin: 1px 8px;
}}

QPushButton#NavButton:hover {{
    background-color: {COLORS['bg_elevated']};
    color: {COLORS['text_primary']};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {COLORS['accent_soft']};
    border-color: {COLORS['accent_soft']};
    border-left: 3px solid {COLORS['accent']};
    color: {COLORS['accent']};
    font-weight: 650;
}}

QFrame#ConnectionCard {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border']};
    border-radius: 7px;
}}

QLabel#ConnectionTitle {{
    color: {COLORS['text_primary']};
    font-size: 11.5px;
    font-weight: 600;
}}

QLabel#ConnectionDetail {{
    color: {COLORS['text_muted']};
    font-size: 10.5px;
}}

QLabel#VersionLabel {{
    color: {COLORS['text_muted']};
    font-family: {FONTS['mono']};
    font-size: 10px;
}}

QFrame#TopBar {{
    background-color: {COLORS['bg_surface']};
    border-bottom: 1px solid {COLORS['border']};
}}

QLabel#PageTitle {{
    color: {COLORS['text_primary']};
    font-size: 20px;
    font-weight: 700;
}}

QLabel#PageSubtitle {{
    color: {COLORS['text_muted']};
    font-size: 11.5px;
}}

QLabel#SectionTitle {{
    color: {COLORS['text_primary']};
    font-size: 13px;
    font-weight: 650;
}}

QLabel#MutedLabel {{
    color: {COLORS['text_muted']};
    font-size: 11.5px;
}}

QLabel#StatusText {{
    background-color: {COLORS['accent_soft']};
    border: 1px solid {COLORS['accent_border']};
    border-radius: 5px;
    color: {COLORS['accent']};
    font-size: 10.5px;
    font-weight: 600;
    padding: 5px 9px;
}}

/* Content surfaces */
QFrame#Card {{
    background-color: {COLORS['bg_surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
}}

QFrame#SubCard {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
}}

QFrame#Stat {{
    background-color: {COLORS['bg_surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
}}

QFrame#Divider {{
    background-color: {COLORS['border']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* Informational and execution banners */
QFrame#MockBanner {{
    background-color: {COLORS['warning_soft']};
    border: 1px solid {COLORS['warning_border']};
    border-left: 3px solid {COLORS['conditional']};
    border-radius: 6px;
}}

QFrame#GeminiBanner, QFrame#InfoBanner {{
    background-color: {COLORS['info_soft']};
    border: 1px solid {COLORS['info_border']};
    border-left: 3px solid {COLORS['info']};
    border-radius: 6px;
}}

QFrame#ErrorBanner {{
    background-color: {COLORS['error_soft']};
    border: 1px solid {COLORS['error_border']};
    border-left: 3px solid {COLORS['reject']};
    border-radius: 6px;
}}

QFrame#SuccessBanner {{
    background-color: #F0F6F2;
    border: 1px solid #D5E5DA;
    border-left: 3px solid {COLORS['accept']};
    border-radius: 6px;
}}

/* Buttons */
QPushButton {{
    background-color: {COLORS['bg_surface']};
    border: 1px solid {COLORS['border_strong']};
    border-radius: 6px;
    color: {COLORS['text_primary']};
    font-size: 12.5px;
    font-weight: 550;
    padding: 7px 13px;
    min-height: 18px;
}}

QPushButton:hover {{
    background-color: {COLORS['bg_elevated']};
    border-color: #B8C3CD;
}}

QPushButton:pressed {{
    background-color: #EEF1F4;
}}

QPushButton:disabled {{
    background-color: #F7F8FA;
    border-color: {COLORS['border']};
    color: #A4ADB7;
}}

QPushButton#PrimaryButton, QPushButton#SuccessButton {{
    background-color: {COLORS['accent']};
    border: 1px solid {COLORS['accent']};
    color: #FFFFFF;
    font-weight: 650;
    padding: 7px 15px;
}}

QPushButton#PrimaryButton:hover, QPushButton#SuccessButton:hover {{
    background-color: {COLORS['accent_hover']};
    border-color: {COLORS['accent_hover']};
}}

QPushButton#PrimaryButton:pressed, QPushButton#SuccessButton:pressed {{
    background-color: {COLORS['accent_pressed']};
    border-color: {COLORS['accent_pressed']};
}}

QPushButton#PrimaryButton:disabled, QPushButton#SuccessButton:disabled {{
    background-color: #E8EDF1;
    border-color: #E8EDF1;
    color: #97A2AD;
}}

QPushButton#DangerButton {{
    background-color: #FFFFFF;
    border: 1px solid {COLORS['error_border']};
    color: {COLORS['reject']};
}}

QPushButton#DangerButton:hover {{
    background-color: {COLORS['error_soft']};
    border-color: {COLORS['reject']};
}}

QPushButton#GhostButton {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {COLORS['text_secondary']};
    padding: 5px 8px;
}}

QPushButton#GhostButton:hover {{
    background-color: {COLORS['bg_elevated']};
    border-color: {COLORS['border']};
    color: {COLORS['text_primary']};
}}

/* Text inputs and selectors */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {COLORS['bg_input']};
    border: 1px solid {COLORS['border_strong']};
    border-radius: 6px;
    color: {COLORS['text_primary']};
    font-size: 12.5px;
    padding: 7px 9px;
    selection-background-color: {COLORS['accent']};
    selection-color: #FFFFFF;
}}

QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover,
QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
    border-color: #B9C5CF;
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {COLORS['border_focus']};
}}

QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    background-color: #F6F7F9;
    color: {COLORS['text_muted']};
}}

QComboBox::drop-down {{ border: none; width: 25px; }}
QComboBox::down-arrow {{ image: url({_ASSETS['down']}); width: 12px; height: 12px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    border: none; background: transparent; width: 18px;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({_ASSETS['up']}); width: 10px; height: 10px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({_ASSETS['down']}); width: 10px; height: 10px;
}}
QComboBox QAbstractItemView {{
    background-color: #FFFFFF;
    border: 1px solid {COLORS['border_strong']};
    color: {COLORS['text_primary']};
    selection-background-color: {COLORS['accent_soft']};
    selection-color: {COLORS['accent']};
    outline: none;
    padding: 4px;
}}

/* Tabs */
QTabWidget::pane {{
    border: none;
    border-top: 1px solid {COLORS['border']};
    background-color: transparent;
    top: -1px;
}}
QTabBar::tab {{
    background-color: transparent;
    color: {COLORS['text_muted']};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 9px 3px;
    margin-right: 22px;
    font-size: 12.5px;
    font-weight: 550;
}}
QTabBar::tab:selected {{
    color: {COLORS['accent']};
    border-bottom: 2px solid {COLORS['accent']};
}}
QTabBar::tab:hover:!selected {{ color: {COLORS['text_primary']}; }}

/* Data tables */
QTableWidget, QTableView {{
    background-color: #FFFFFF;
    alternate-background-color: #FAFBFC;
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    gridline-color: {COLORS['grid']};
    color: {COLORS['text_primary']};
    selection-background-color: {COLORS['accent_soft']};
    selection-color: {COLORS['text_primary']};
    font-size: 12px;
    outline: none;
}}
QTableWidget::item, QTableView::item {{
    padding: 7px 8px;
    border-bottom: 1px solid #EEF1F4;
}}
QTableWidget::item:hover, QTableView::item:hover {{ background-color: #F5F8FA; }}
QHeaderView {{ background-color: #F8FAFB; border: none; }}
QHeaderView::section {{
    background-color: #F8FAFB;
    color: {COLORS['text_secondary']};
    border: none;
    border-bottom: 1px solid {COLORS['border']};
    padding: 8px 9px;
    font-weight: 650;
    font-size: 10.5px;
    text-align: left;
}}
QTableCornerButton::section {{ background-color: #F8FAFB; border: none; }}

/* Progress and scrollbars */
QProgressBar {{
    background-color: #E9EEF2;
    border: none;
    border-radius: 4px;
    height: 9px;
    text-align: center;
    color: {COLORS['text_secondary']};
    font-size: 10px;
}}
QProgressBar::chunk {{ background-color: {COLORS['accent']}; border-radius: 4px; }}
QScrollArea {{ border: none; background-color: transparent; }}
QScrollBar:vertical {{ background-color: transparent; width: 9px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background-color: #CBD3DB; border-radius: 4px; min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background-color: #AEB9C4; }}
QScrollBar:horizontal {{ background-color: transparent; height: 9px; margin: 2px; }}
QScrollBar::handle:horizontal {{
    background-color: #CBD3DB; border-radius: 4px; min-width: 28px;
}}
QScrollBar::handle:horizontal:hover {{ background-color: #AEB9C4; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0px; width: 0px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* Status bar and controls */
QStatusBar {{
    background-color: #FFFFFF;
    border-top: 1px solid {COLORS['border']};
    color: {COLORS['text_muted']};
    font-size: 10.5px;
}}
QStatusBar::item {{ border: none; }}
QCheckBox {{ spacing: 8px; color: {COLORS['text_primary']}; font-size: 12.5px; }}
QCheckBox::indicator {{
    width: 15px; height: 15px; border: 1px solid {COLORS['border_strong']};
    border-radius: 4px; background-color: #FFFFFF;
}}
QCheckBox::indicator:hover {{ border-color: {COLORS['accent']}; }}
QCheckBox::indicator:checked {{
    background-color: {COLORS['accent']}; border-color: {COLORS['accent']};
    image: url({_ASSETS['check']});
}}
QToolTip {{
    background-color: #FFFFFF; border: 1px solid {COLORS['border_strong']};
    color: {COLORS['text_primary']}; padding: 5px 8px; border-radius: 5px;
    font-size: 11px;
}}
QDialog, QMessageBox {{ background-color: #FFFFFF; }}
"""

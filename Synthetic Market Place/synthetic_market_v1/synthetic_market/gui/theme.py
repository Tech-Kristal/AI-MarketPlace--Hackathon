from __future__ import annotations

APP_VERSION = "1.0.0"

# Exact design system palette
COLORS = {
    "bg_root": "#101216",        # Main background
    "bg_sidebar": "#14171D",     # Sidebar & chrome
    "bg_surface": "#191D24",     # Primary card/surface
    "bg_elevated": "#202630",    # Elevated / hover / input surface
    "bg_surface_alt": "#202630", # Alias for compatibility
    "bg_input": "#12151B",       # Recessed input well
    "border": "#2B313B",         # Hairline structural border
    "border_strong": "#3B4452",  # Hover / active border
    "border_focus": "#434847",   # Focus ring (accent)
    "text_primary": "#E8ECF2",   # High-contrast readable text
    "text_secondary": "#929BAA", # Supporting labels & subtitles
    "text_muted": "#667085",     # Captions, placeholders, empty states
    "accent": "#10B981",         # Restrained emerald accent
    "accent_hover": "#34D399",
    "accent_pressed": "#059669",
    "accent_soft": "#132922",    # Subtle emerald tint background
    "accent_border": "#1F5B46",
    "accept": "#34D399",         # Accept decision
    "conditional": "#D99B26",    # Restrained amber warning
    "warning_soft": "#261E11",
    "warning_border": "#594218",
    "reject": "#DC6B6B",         # Restrained red error
    "error_soft": "#291618",
    "error_border": "#5C282B",
    "info": "#60A5FA",           # Muted slate-blue info
    "info_soft": "#142030",
    "info_border": "#264263",
    "violet": "#A78BFA",         # Image provenance (muted)
}

# 4px spacing tokens
SPACE = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 20,
    "2xl": 24,
}

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 12.5px;
    color: {COLORS['text_primary']};
}}

QMainWindow, QWidget#RootWidget {{
    background-color: {COLORS['bg_root']};
}}

/* ---- Sidebar ---- */
QFrame#Sidebar {{
    background-color: {COLORS['bg_sidebar']};
    border-right: 1px solid {COLORS['border']};
}}

QLabel#BrandTitle {{
    font-size: 13.5px;
    font-weight: 600;
    color: {COLORS['text_primary']};
    letter-spacing: -0.1px;
}}

QLabel#BrandSubtitle {{
    font-size: 10.5px;
    color: {COLORS['text_muted']};
    font-weight: 500;
}}

QLabel#NavSectionLabel {{
    font-size: 10px;
    font-weight: 600;
    color: {COLORS['text_muted']};
    letter-spacing: 0.7px;
    padding: 8px 10px 4px 10px;
}}

QPushButton#NavButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    color: {COLORS['text_secondary']};
    font-size: 12.5px;
    font-weight: 500;
    padding: 7px 10px;
    text-align: left;
}}

QPushButton#NavButton:hover {{
    background-color: {COLORS['bg_elevated']};
    color: {COLORS['text_primary']};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border']};
    color: {COLORS['text_primary']};
    font-weight: 600;
}}

QLabel#VersionLabel {{
    color: {COLORS['text_muted']};
    font-size: 11px;
}}

/* ---- Top header bar ---- */
QFrame#TopBar {{
    background-color: {COLORS['bg_root']};
    border-bottom: 1px solid {COLORS['border']};
}}

QLabel#PageTitle {{
    font-size: 16px;
    font-weight: 600;
    color: {COLORS['text_primary']};
    letter-spacing: -0.2px;
}}

QLabel#PageSubtitle {{
    font-size: 11.5px;
    color: {COLORS['text_secondary']};
}}

QLabel#SectionTitle {{
    font-size: 13px;
    font-weight: 600;
    color: {COLORS['text_primary']};
}}

QLabel#MutedLabel {{
    color: {COLORS['text_secondary']};
    font-size: 11.5px;
}}

/* ---- Surfaces ---- */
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

QFrame#Divider {{
    background-color: {COLORS['border']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* ---- Restrained status banners ---- */
QFrame#MockBanner {{
    background-color: {COLORS['warning_soft']};
    border: 1px solid {COLORS['warning_border']};
    border-radius: 6px;
}}

QFrame#GeminiBanner {{
    background-color: {COLORS['info_soft']};
    border: 1px solid {COLORS['info_border']};
    border-radius: 6px;
}}

QFrame#InfoBanner {{
    background-color: {COLORS['bg_surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
}}

QFrame#ErrorBanner {{
    background-color: {COLORS['error_soft']};
    border: 1px solid {COLORS['error_border']};
    border-radius: 6px;
}}

QFrame#SuccessBanner {{
    background-color: {COLORS['accent_soft']};
    border: 1px solid {COLORS['accent_border']};
    border-radius: 6px;
}}

/* ---- Buttons ---- */
QPushButton {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 6px 12px;
    color: {COLORS['text_primary']};
    font-size: 12px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: #262E3A;
    border-color: {COLORS['border_strong']};
}}

QPushButton:pressed {{
    background-color: #1A2029;
}}

QPushButton:disabled {{
    background-color: {COLORS['bg_surface']};
    color: {COLORS['text_muted']};
    border-color: {COLORS['border']};
}}

QPushButton#PrimaryButton {{
    background-color: {COLORS['accent']};
    border: 1px solid {COLORS['accent']};
    color: #091510;
    font-weight: 600;
    padding: 6px 14px;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {COLORS['accent_hover']};
    border-color: {COLORS['accent_hover']};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {COLORS['accent_pressed']};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: {COLORS['accent_soft']};
    border-color: {COLORS['accent_border']};
    color: #4D8B74;
}}

QPushButton#SuccessButton {{
    background-color: {COLORS['accent']};
    border: 1px solid {COLORS['accent']};
    color: #091510;
    font-weight: 600;
    padding: 7px 16px;
}}

QPushButton#SuccessButton:hover {{
    background-color: {COLORS['accent_hover']};
}}

QPushButton#DangerButton {{
    background-color: transparent;
    border: 1px solid {COLORS['error_border']};
    color: {COLORS['reject']};
    font-weight: 500;
    padding: 6px 12px;
}}

QPushButton#DangerButton:hover {{
    background-color: {COLORS['error_soft']};
    border-color: {COLORS['reject']};
}}

QPushButton#GhostButton {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {COLORS['text_secondary']};
    padding: 5px 10px;
}}

QPushButton#GhostButton:hover {{
    background-color: {COLORS['bg_elevated']};
    color: {COLORS['text_primary']};
}}

/* ---- Inputs ---- */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {COLORS['bg_input']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 6px 10px;
    color: {COLORS['text_primary']};
    font-size: 12.5px;
    selection-background-color: {COLORS['accent_border']};
    selection-color: {COLORS['text_primary']};
}}

QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover,
QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
    border-color: {COLORS['border_strong']};
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {COLORS['accent']};
}}

QComboBox::drop-down {{
    border: none;
    width: 22px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border']};
    color: {COLORS['text_primary']};
    selection-background-color: {COLORS['accent_soft']};
    selection-color: {COLORS['accent']};
    outline: none;
    padding: 4px;
}}

/* ---- Tabs (clean underline style) ---- */
QTabWidget::pane {{
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    background-color: {COLORS['bg_surface']};
    top: -1px;
}}

QTabBar::tab {{
    background-color: transparent;
    color: {COLORS['text_secondary']};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 14px;
    margin-right: 4px;
    font-size: 12.5px;
    font-weight: 500;
}}

QTabBar::tab:selected {{
    color: {COLORS['text_primary']};
    border-bottom: 2px solid {COLORS['accent']};
    font-weight: 600;
}}

QTabBar::tab:hover:!selected {{
    color: {COLORS['text_primary']};
}}

/* ---- Tables ---- */
QTableWidget, QTableView {{
    background-color: {COLORS['bg_surface']};
    alternate-background-color: #161A20;
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    gridline-color: #232831;
    color: {COLORS['text_primary']};
    selection-background-color: {COLORS['bg_elevated']};
    selection-color: {COLORS['text_primary']};
    font-size: 12px;
}}

QTableWidget::item, QTableView::item {{
    padding: 4px 8px;
    border-bottom: 1px solid #222730;
}}

QHeaderView::section {{
    background-color: {COLORS['bg_sidebar']};
    color: {COLORS['text_secondary']};
    border: none;
    border-bottom: 1px solid {COLORS['border']};
    padding: 7px 10px;
    font-weight: 600;
    font-size: 11px;
}}

/* ---- Progress Bar ---- */
QProgressBar {{
    background-color: {COLORS['bg_input']};
    border: 1px solid {COLORS['border']};
    border-radius: 5px;
    height: 16px;
    text-align: center;
    color: {COLORS['text_primary']};
    font-size: 10.5px;
    font-weight: 600;
}}

QProgressBar::chunk {{
    background-color: {COLORS['accent']};
    border-radius: 4px;
}}

/* ---- Scrollbars ---- */
QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollBar:vertical {{
    background-color: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background-color: #2F3642;
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: #424B5B;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    height: 0px;
    width: 0px;
}}

QScrollBar:horizontal {{
    background-color: transparent;
    height: 8px;
    margin: 2px;
}}

QScrollBar::handle:horizontal {{
    background-color: #2F3642;
    border-radius: 4px;
    min-width: 24px;
}}

/* ---- Status bar ---- */
QStatusBar {{
    background-color: {COLORS['bg_sidebar']};
    border-top: 1px solid {COLORS['border']};
    color: {COLORS['text_muted']};
    font-size: 11px;
}}

/* ---- CheckBox ---- */
QCheckBox {{
    spacing: 8px;
    color: {COLORS['text_primary']};
    font-size: 12px;
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid {COLORS['border_strong']};
    border-radius: 4px;
    background-color: {COLORS['bg_input']};
}}

QCheckBox::indicator:checked {{
    background-color: {COLORS['accent']};
    border-color: {COLORS['accent']};
}}

/* ---- Tooltips ---- */
QToolTip {{
    background-color: {COLORS['bg_elevated']};
    border: 1px solid {COLORS['border_strong']};
    color: {COLORS['text_primary']};
    padding: 4px 8px;
    border-radius: 5px;
    font-size: 11.5px;
}}

/* ---- Dialogs ---- */
QDialog, QMessageBox {{
    background-color: {COLORS['bg_surface']};
}}
"""

BG = "#0e1117"
PANEL = "#161b24"
PANEL_ALT = "#1c2330"
BORDER = "#2a3345"
TEXT = "#e6e9f0"
MUTED = "#8b94a7"
ACCENT = "#5b8cff"
ACCENT_HOVER = "#7aa2ff"
GOOD = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"

VERDICT_COLORS = {"ACCEPT": GOOD, "CONDITIONAL": WARN, "REJECT": BAD}

STYLESHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; font-size: 13px; }}
QMainWindow, QStackedWidget > QWidget {{ background: {BG}; }}
QLabel {{ background: transparent; }}
QFrame#panel QLabel, QFrame#card QLabel {{ background: transparent; }}
QFrame#sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
QLabel#appTitle {{ font-size: 18px; font-weight: 700; color: {TEXT}; padding: 6px 4px; }}
QLabel#pageTitle {{ font-size: 22px; font-weight: 700; }}
QLabel#subtle {{ color: {MUTED}; }}
QLabel#sectionTitle {{ font-size: 14px; font-weight: 600; color: {TEXT}; }}
QLabel#warning {{ color: {WARN}; }}
QLabel#error {{ color: {BAD}; }}
QLabel#success {{ color: {GOOD}; }}
QFrame#card, QFrame#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#cardValue {{ font-size: 24px; font-weight: 700; color: {TEXT}; }}
QLabel#cardLabel {{ color: {MUTED}; font-size: 12px; }}
QListWidget#nav {{ background: transparent; border: none; outline: none; padding: 6px; }}
QListWidget#nav::item {{ padding: 10px 12px; border-radius: 8px; color: {MUTED}; }}
QListWidget#nav::item:selected {{ background: {PANEL_ALT}; color: {TEXT}; }}
QListWidget#nav::item:hover {{ background: {PANEL_ALT}; }}
QPushButton {{ background: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px; color: {TEXT}; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {MUTED}; border-color: {BORDER}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: #ffffff; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#danger {{ color: {BAD}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 7px; padding: 6px 8px; selection-background-color: {ACCENT};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {PANEL_ALT}; border: 1px solid {BORDER}; selection-background-color: {ACCENT}; }}
QTableWidget, QTableView {{
    background: {PANEL}; alternate-background-color: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 8px;
    gridline-color: {BORDER}; selection-background-color: {ACCENT}; selection-color: #ffffff;
}}
QHeaderView::section {{ background: {PANEL_ALT}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER}; padding: 6px; font-weight: 600; }}
QProgressBar {{ background: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 6px; text-align: center; height: 16px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
QScrollBar:vertical {{ background: {BG}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar:horizontal {{ background: {BG}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QCheckBox {{ spacing: 8px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QToolTip {{ background: {PANEL_ALT}; color: {TEXT}; border: 1px solid {BORDER}; }}
"""

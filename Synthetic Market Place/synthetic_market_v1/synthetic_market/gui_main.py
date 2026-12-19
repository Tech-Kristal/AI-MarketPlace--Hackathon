from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from config.settings import load_settings
from database.db import connect
from gui.main_window import MainWindow
from gui.theme import STYLESHEET


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()

    # Ensure database schema and safe migrations are applied on startup.
    conn = connect(settings.db_path)
    conn.close()

    app = QApplication(sys.argv)
    app.setApplicationName("Synthetic Market V1")
    app.setStyleSheet(STYLESHEET)

    window = MainWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

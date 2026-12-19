from __future__ import annotations

import logging
import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .config import APP_NAME, data_dir
    from .gui.main_window import MainWindow
    from .gui.theme import STYLESHEET
    from .services import AppContext

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(STYLESHEET)
    ctx = AppContext.open()
    window = MainWindow(ctx)
    window.statusBar().showMessage(f"Data folder: {data_dir()}")
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

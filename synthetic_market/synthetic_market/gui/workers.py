from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from PySide6.QtCore import QThread, Signal

log = logging.getLogger(__name__)

TaskFn = Callable[[Callable[[int, int], None], threading.Event], Any]


class BackgroundTask(QThread):
    """Runs `fn(progress, cancel_event)` on a worker thread.

    Signals are delivered to the GUI thread. The function must not touch widgets.
    """

    progress = Signal(int, int)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: TaskFn, parent=None) -> None:
        super().__init__(parent)
        self._fn = fn
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:  # runs on the worker thread
        try:
            result = self._fn(self._report, self.cancel_event)
        except Exception as exc:  # reported to the user, never crashes the app
            log.exception("Background task failed")
            message = str(exc) or type(exc).__name__
            self.failed.emit(message)
        else:
            self.succeeded.emit(result)

    def _report(self, done: int, total: int) -> None:
        self.progress.emit(done, total)

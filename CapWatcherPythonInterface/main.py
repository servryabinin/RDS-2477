"""CapWatcher — макет интерфейса системы детекции дефектов крышек (PySide6)."""
from __future__ import annotations

import logging
import sys

from app.logging_service import configure_logging
from app.main_window import MainWindow
from app.startup_initialization import (
    StartupInitializationWindow,
    StartupInitializer,
)
from app.theme import STYLE
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("CapWatcher")
    configure_logging()
    logging.getLogger("CapWatcher").info("CapWatcher запущен")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 9))
    app.setStyleSheet(STYLE)

    splash = StartupInitializationWindow()
    state = {"window": None}

    def _on_initialization_completed(window) -> None:
        state["window"] = window

    def _show_main_window() -> None:
        window = state["window"]
        if window is None:
            app.quit()
            return
        window.show()
        window.raise_()
        window.activateWindow()
        splash.close()

    initializer = StartupInitializer(splash, MainWindow)
    initializer.completed.connect(_on_initialization_completed)
    splash.continued.connect(_show_main_window)
    splash.show()
    app.processEvents()
    QTimer.singleShot(0, initializer.start)
    try:
        return app.exec()
    finally:
        logging.getLogger("CapWatcher").info("CapWatcher завершает работу")
        logging.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())

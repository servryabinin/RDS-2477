"""CapWatcher — макет интерфейса системы детекции дефектов крышек (PySide6)."""
from __future__ import annotations

import logging
import sys

from app.logging_service import configure_logging
from app.main_window import MainWindow
from app.theme import STYLE
from PySide6.QtCore import Qt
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

    window = MainWindow()
    window.show()
    try:
        return app.exec()
    finally:
        logging.getLogger("CapWatcher").info("CapWatcher завершает работу")
        logging.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())

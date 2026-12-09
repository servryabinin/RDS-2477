"""Единая запись системных событий в файл и журнал интерфейса."""
from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import threading
from collections import deque
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QStandardPaths,
    QtMsgType,
    Signal,
    qInstallMessageHandler,
)

from Settings.folders import PROJECT_ROOT


LOG_DIRECTORY = PROJECT_ROOT / "Logs"
LOG_FILE = LOG_DIRECTORY / "capwatcher.log"
_UI_HISTORY_LIMIT = 2_000
_bridge: SystemLogBridge | None = None
_configured = False


class SystemLogBridge(QObject):
    """Доставляет форматированные записи логгера в GUI-поток."""

    messageReady = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._history: deque[str] = deque(maxlen=_UI_HISTORY_LIMIT)
        self._lock = threading.Lock()

    def publish(self, message: str) -> None:
        with self._lock:
            self._history.append(message)
        self.messageReady.emit(message)

    def history(self) -> list[str]:
        with self._lock:
            return list(self._history)


class JournalLogHandler(logging.Handler):
    """Отправляет все уровни логирования в журнал событий."""

    def __init__(self, bridge: SystemLogBridge) -> None:
        super().__init__(logging.DEBUG)
        self._bridge = bridge

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._bridge.publish(self.format(record))
        except Exception:
            self.handleError(record)


def get_log_bridge() -> SystemLogBridge:
    global _bridge
    if _bridge is None:
        _bridge = SystemLogBridge()
    return _bridge


def configure_logging() -> SystemLogBridge:
    """Включает файловые логи, UI-мост и перехват необработанных ошибок."""
    global _configured
    bridge = get_log_bridge()
    if _configured:
        return bridge

    global LOG_DIRECTORY, LOG_FILE
    try:
        LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    except OSError:
        writable_root = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
        if not writable_root:
            writable_root = os.getenv("LOCALAPPDATA") or str(Path.home())
        LOG_DIRECTORY = Path(writable_root) / "Logs"
        LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
        LOG_FILE = LOG_DIRECTORY / "capwatcher.log"
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | "
        "%(processName)s/%(threadName)s | %(module)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    journal_formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    file_handler = logging.handlers.TimedRotatingFileHandler(
        LOG_FILE,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
        delay=True,
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)
    journal_handler = JournalLogHandler(bridge)
    journal_handler.setFormatter(journal_formatter)
    root.addHandler(file_handler)
    root.addHandler(journal_handler)
    logging.getLogger("CapWatcher.Logging").info(
        "Файловый журнал: %s (ежедневная ротация, хранится 30 архивов)", LOG_FILE
    )

    for logger_name in ("PySide6", "shiboken6", "urllib3", "PIL"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    logging.captureWarnings(True)
    _install_exception_hooks()
    qInstallMessageHandler(_qt_message_handler)
    _configured = True
    return bridge


def _install_exception_hooks() -> None:
    def log_uncaught(
        exc_type: type[BaseException],
        exc_value: BaseException,
        traceback,
        source: str,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, traceback)
            return
        logging.getLogger("CapWatcher.Exception").critical(
            "Необработанное исключение (%s)", source,
            exc_info=(exc_type, exc_value, traceback),
        )

    def sys_hook(exc_type, exc_value, traceback) -> None:
        log_uncaught(exc_type, exc_value, traceback, "главный поток")

    def thread_hook(args: threading.ExceptHookArgs) -> None:
        thread_name = args.thread.name if args.thread is not None else "неизвестный поток"
        log_uncaught(args.exc_type, args.exc_value, args.exc_traceback, thread_name)

    def unraisable_hook(args: sys.UnraisableHookArgs) -> None:
        logging.getLogger("CapWatcher.Exception").error(
            "Исключение в финализаторе объекта %r",
            args.object,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = sys_hook
    threading.excepthook = thread_hook
    sys.unraisablehook = unraisable_hook


def _qt_message_handler(mode: QtMsgType, context, message: str) -> None:
    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }
    file_name = getattr(context, "file", None) or "Qt"
    line = getattr(context, "line", 0) or 0
    logging.getLogger("CapWatcher.Qt").log(
        levels.get(mode, logging.INFO), "%s:%s | %s", file_name, line, message
    )

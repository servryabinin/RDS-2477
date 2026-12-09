"""Окно стартовой проверки оборудования и каталогов настроек."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Enums import CAMERA_TYPES
from Settings import (
    CAMERA_SETTINGS_FOLDER,
    DETECTOR_SETTINGS_FOLDER,
    MODULE_SETTINGS_FOLDER,
    RECIPE_SETTINGS_FOLDER,
)
from .theme import ACCENT, BORDER, NG_COLOR, OK_COLOR, SURFACE, TEXT, TEXT_SECONDARY, WARNING
from .theme import em

logger = logging.getLogger("CapWatcher.Startup")

COMPONENTS = (
    ("cameras", "Подключение камер: 0"),
    ("module", "Подключение модуля: проверяется"),
    ("folders", "Проверка папок: 0"),
)

STATE_COLORS = {
    "pending": TEXT_SECONDARY,
    "running": WARNING,
    "ok": OK_COLOR,
    "warning": WARNING,
    "failed": NG_COLOR,
}


class StartupInitializationWindow(QWidget):
    continued = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CapWatcher — Инициализация")
        self.setFixedSize(520, 690)
        self.setObjectName("StartupInitializationWindow")
        self.setStyleSheet(
            f"QWidget#StartupInitializationWindow {{ background:{SURFACE}; }}"
        )
        self._dots: dict[str, QLabel] = {}
        self._labels: dict[str, QLabel] = {}
        self._states = {key: "pending" for key, _ in COMPONENTS}

        root = QVBoxLayout(self)
        root.setContentsMargins(em(2.0), em(1.7), em(2.0), em(1.7))
        root.setSpacing(0)

        title = QLabel("CapWatcher")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            f"font-size:22px; font-weight:800; color:{ACCENT}; "
            "letter-spacing:0.4px; background:transparent; border:none;"
        )
        root.addWidget(title)
        root.addSpacing(em(0.25))

        subtitle = QLabel("Инициализация оборудования и настроек")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(
            f"font-size:13px; color:{TEXT_SECONDARY}; background:transparent; border:none;"
        )
        root.addWidget(subtitle)
        root.addSpacing(em(1.2))
        root.addWidget(self._separator())
        root.addSpacing(em(0.9))

        for key, text in COMPONENTS:
            root.addWidget(self._component_row(key, text))
            root.addSpacing(em(0.5))

        root.addSpacing(em(0.4))
        root.addWidget(self._separator())
        root.addSpacing(em(0.9))

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        root.addWidget(self.progress)
        root.addSpacing(em(0.7))

        self.status = QLabel("Проверка компонентов…")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        self.status.setStyleSheet(
            f"font-size:13px; font-weight:700; color:{WARNING}; "
            "background:transparent; border:none;"
        )
        root.addWidget(self.status)
        root.addStretch(1)

        self.continue_button = QPushButton("Продолжить")
        self.continue_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.continue_button.setMinimumHeight(em(2.7))
        self.continue_button.setEnabled(False)
        self.continue_button.clicked.connect(self.continued)
        root.addWidget(self.continue_button)
        self._center_on_screen()

    @staticmethod
    def _separator() -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{BORDER}; border:none;")
        return line

    def _component_row(self, key: str, text: str) -> QWidget:
        row = QWidget()
        row.setStyleSheet("background:transparent; border:none;")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.85))

        dot = QLabel()
        dot.setFixedSize(em(1.0), em(1.0))
        dot.setStyleSheet(
            f"background:{STATE_COLORS['pending']}; border-radius:{em(0.5)}px; border:none;"
        )
        self._dots[key] = dot
        layout.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)

        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet(
            f"font-size:13px; font-weight:600; color:{TEXT}; background:transparent; border:none;"
        )
        self._labels[key] = label
        layout.addWidget(label, 1)
        return row

    def set_component(self, key: str, state: str, detail: str) -> None:
        if key not in self._dots:
            return
        state = state if state in STATE_COLORS else "pending"
        self._states[key] = state
        color = STATE_COLORS[state]
        dot = self._dots[key]
        dot.setStyleSheet(
            f"background:{color}; border-radius:{em(0.5)}px; border:none;"
        )
        self._labels[key].setText(detail)
        self._labels[key].setStyleSheet(
            f"font-size:13px; font-weight:600; color:{TEXT if state == 'ok' else color}; "
            "background:transparent; border:none;"
        )

    def set_progress(self, value: int) -> None:
        self.progress.setValue(max(0, min(100, value)))

    def mark_ready(self) -> None:
        warnings = sum(state != "ok" for state in self._states.values())
        if warnings:
            self.status.setText(f"Проверка завершена. Замечаний: {warnings}")
            color = WARNING
        else:
            self.status.setText("Все проверки пройдены")
            color = OK_COLOR
        self.status.setStyleSheet(
            f"font-size:13px; font-weight:700; color:{color}; background:transparent; border:none;"
        )
        self.progress.setValue(100)
        self.continue_button.setEnabled(True)

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geometry = self.frameGeometry()
            geometry.moveCenter(screen.availableGeometry().center())
            self.move(geometry.topLeft())


class StartupInitializer(QObject):
    """Проводит проверки, затем создаёт главное окно приложения."""

    completed = Signal(object)
    CAMERA_TIMEOUT_MS = 7000

    def __init__(self, splash: StartupInitializationWindow, build_main_window) -> None:
        super().__init__(splash)
        self.splash = splash
        self.build_main_window = build_main_window
        self.main_window = None
        self.camera_manager = None
        self._pending_cameras = set()
        self._camera_results: dict[object, bool] = {}
        self._completed_steps = 0
        self._total_steps = len(CAMERA_TYPES) + 5
        self._camera_timeout = QTimer(self)
        self._camera_timeout.setSingleShot(True)
        self._camera_timeout.timeout.connect(self._on_camera_timeout)

    def start(self) -> None:
        self._check_settings_folders()
        self.splash.set_component("module", "running", "Подключение модуля: проверяется")
        self.splash.set_component("cameras", "running", "Подключение камер: 0")
        self.splash.set_progress(self._progress_value())
        QTimer.singleShot(0, self._build_and_check_module)

    def _check_settings_folders(self) -> None:
        folders = (
            RECIPE_SETTINGS_FOLDER,
            DETECTOR_SETTINGS_FOLDER,
            CAMERA_SETTINGS_FOLDER,
            MODULE_SETTINGS_FOLDER,
        )
        existing = sum(folder.is_dir() for folder in folders)
        state = "ok" if existing == len(folders) else "warning"
        self.splash.set_component(
            "folders", state, f"Проверка папок: {existing}"
        )
        self._completed_steps += len(folders)
        self.splash.set_progress(self._progress_value())

    def _build_and_check_module(self) -> None:
        try:
            self.main_window = self.build_main_window()
            self.camera_manager = self.main_window.cameras
        except Exception as exc:  # noqa: BLE001
            logger.exception("Не удалось подготовить главное окно")
            self.splash.set_component("module", "failed", "Подключение модуля: ошибка")
            self.splash.set_component("cameras", "failed", "Подключение камер: 0")
            self._completed_steps += 2
            self.splash.set_progress(100)
            self.splash.continue_button.setText("Закрыть")
            self.splash.mark_ready()
            self.completed.emit(None)
            return

        settings_page = self.main_window.settings
        module = settings_page.active_module
        if module is not None and module.connected:
            self.splash.set_component("module", "ok", "Подключение модуля: установлено")
        else:
            self.splash.set_component("module", "warning", "Подключение модуля: нет соединения")
        self._completed_steps += 1
        self.splash.set_progress(self._progress_value())
        self._probe_cameras()

    def _probe_cameras(self) -> None:
        manager = self.camera_manager
        if manager is None:
            self.splash.set_component("cameras", "failed", "Подключение камер: 0")
            self._complete()
            return
        manager.frameGrabbed.connect(self._on_frame_grabbed)
        try:
            manager.refresh()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Не удалось обновить список камер")
            self.splash.set_component("cameras", "failed", "Подключение камер: 0")
            self._completed_steps += len(CAMERA_TYPES)
            self.splash.set_progress(self._progress_value())
            self._complete()
            return

        for camera in CAMERA_TYPES:
            serial = manager.config.serial_for(camera)
            if not serial:
                self._camera_results[camera] = False
                self._completed_steps += 1
                continue
            if not manager.is_connected(camera):
                self._camera_results[camera] = False
                self._completed_steps += 1
                continue
            self._pending_cameras.add(camera)

        self._update_camera_progress()
        if not self._pending_cameras:
            self._finish_camera_checks()
            return

        self._camera_timeout.start(self.CAMERA_TIMEOUT_MS)
        for camera in tuple(self._pending_cameras):
            try:
                manager.grab_frame(camera)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Не удалось проверить камеру %s", camera.label)
                self._record_camera_result(camera, False)

    def _on_frame_grabbed(self, camera, image, _message: str) -> None:
        if camera not in self._pending_cameras:
            return
        self._record_camera_result(camera, image is not None)

    def _record_camera_result(self, camera, connected: bool) -> None:
        self._pending_cameras.discard(camera)
        self._camera_results[camera] = connected
        self._completed_steps += 1
        self.splash.set_progress(self._progress_value())
        self._update_camera_progress()
        if not self._pending_cameras:
            self._camera_timeout.stop()
            self._finish_camera_checks()

    def _on_camera_timeout(self) -> None:
        for camera in tuple(self._pending_cameras):
            self._record_camera_result(camera, False)

    def _update_camera_progress(self) -> None:
        connected = sum(self._camera_results.values())
        detail = f"Подключение камер: {connected}"
        if self._pending_cameras:
            self.splash.set_component("cameras", "running", detail)
        else:
            state = "ok" if connected == len(CAMERA_TYPES) else "warning"
            self.splash.set_component("cameras", state, detail)

    def _finish_camera_checks(self) -> None:
        if self.camera_manager is not None:
            try:
                self.camera_manager.frameGrabbed.disconnect(self._on_frame_grabbed)
            except (RuntimeError, TypeError):
                pass
        self._complete()

    def _progress_value(self) -> int:
        return int(100 * self._completed_steps / max(self._total_steps, 1))

    def _complete(self) -> None:
        self.splash.mark_ready()
        self.completed.emit(self.main_window)

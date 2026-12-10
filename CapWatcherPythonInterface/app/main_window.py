"""Главное окно CapWatcher."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMessageBox,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from Settings import LocalConfig

from .camera_service import CameraManager
from .image_saving_service import ImageSavingService
from .pages.about import AboutPage
from .pages.camera_admin import CameraAdminPage
from .pages.detectors import DetectorsPage
from .pages.home import HomePage
from .pages.logs import LogsPage
from .pages.recipes import RecipesPage
from .pages.settings import SettingsPage
from .theme import em
from .widgets import HeaderBar


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CapWatcher")

        self.local_config = LocalConfig()
        self.cameras = CameraManager(self.local_config, self)
        self.image_saving_service = ImageSavingService()

        central = QWidget()
        central.setObjectName("Root")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.header = HeaderBar()
        layout.addWidget(self.header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)

        self.home = HomePage(
            self.cameras,
            self.local_config,
            image_saving_service=self.image_saving_service,
        )
        self.recipes = RecipesPage()
        self.detectors = DetectorsPage()
        self.settings = SettingsPage(
            self.cameras, image_saving_service=self.image_saving_service
        )
        self.logs = LogsPage()
        self.about = AboutPage()
        self.camera_admin = CameraAdminPage(self.local_config, self.cameras)
        self.settings.moduleConnected.connect(self.home.set_module_connected)

        self.recipes.set_home(self.home)
        self.detectors.set_home(self.home)
        self.settings.set_home(self.home)
        self.recipes.set_camera_manager(self.cameras)
        self.detectors.set_camera_manager(self.cameras)
        self.home.quick_setup.settingsSaved.connect(
            self.detectors.mark_external_change
        )

        self.tabs.addTab(self.home, "Главная")
        self.tabs.addTab(self.recipes, "Рецепты")
        self.tabs.addTab(self.detectors, "Детекторы")
        self.tabs.addTab(self.camera_admin, "Администрирование камер")
        self.tabs.addTab(self.settings, "Настройки камер и модуля")
        self.tabs.addTab(self.logs, "Журнал событий")
        self.tabs.addTab(self.about, "О нас")
        self._last_tab_index = self.tabs.currentIndex()
        self._restoring_tab = False
        self._restart_requested = False
        self.tabs.currentChanged.connect(self._on_tab_changed)

        # Небольшие поля вокруг рабочей области: карточки «плавают» на фоне.
        tabs_host = QWidget()
        tabs_host.setObjectName("TabsHost")
        tabs_layout = QVBoxLayout(tabs_host)
        tabs_layout.setContentsMargins(em(0.9), em(0.25), em(0.9), em(0.8))
        tabs_layout.setSpacing(0)
        tabs_layout.addWidget(self.tabs)
        layout.addWidget(tabs_host, 1)

        self.setCentralWidget(central)

        # Размер окна — доля доступного экрана, а не абсолютные пиксели.
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(int(available.width() * 0.95), int(available.height() * 0.95))
            frame = self.frameGeometry()
            frame.moveCenter(available.center())
            self.move(frame.topLeft())

    def _on_tab_changed(self, index: int) -> None:
        if self._restoring_tab:
            self._restoring_tab = False
            self._last_tab_index = index
            return

        previous_index = self._last_tab_index
        admin_index = self.tabs.indexOf(self.camera_admin)
        if (
            previous_index == admin_index
            and index != admin_index
            and self.camera_admin.has_pending_changes
        ):
            answer = QMessageBox.question(
                self,
                "Изменения камер",
                "Состав камер изменён. Чтобы новые назначения применились ко "
                "всем страницам и обработчикам, рекомендуется перезапустить "
                "приложение. Перезапустить сейчас?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self._restart_requested = True
                self.close()
                return

            self._restoring_tab = True
            self.tabs.setCurrentIndex(previous_index)
            return

        self._last_tab_index = index
        if self.tabs.widget(index) is self.logs:
            self.logs.refresh()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self.home.coordinator.close()
        self.settings.disconnect_active_module()
        self.cameras.shutdown()
        if self._restart_requested:
            if getattr(sys, "frozen", False):
                program = sys.executable
                arguments = sys.argv[1:]
            else:
                program = sys.executable
                arguments = [str(Path(sys.argv[0]).resolve()), *sys.argv[1:]]
            started = QProcess.startDetached(program, arguments, str(Path.cwd()))
            if isinstance(started, tuple):
                started = started[0]
            if not started:
                QMessageBox.warning(
                    self,
                    "Перезапуск приложения",
                    "Не удалось запустить новую копию приложения. "
                    "Запустите его вручную, чтобы применить изменения камер.",
                )
        super().closeEvent(event)

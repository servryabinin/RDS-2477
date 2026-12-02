"""Главное окно CapWatcher."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMainWindow, QTabWidget, QVBoxLayout, QWidget

from .pages.detectors import DetectorsPage
from .pages.home import HomePage
from .pages.recipes import RecipesPage
from .pages.settings import SettingsPage
from .theme import em
from .widgets import HeaderBar


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CapWatcher")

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

        self.home = HomePage()
        self.recipes = RecipesPage()
        self.detectors = DetectorsPage()
        self.settings = SettingsPage()

        self.tabs.addTab(self.home, "Главная")
        self.tabs.addTab(self.recipes, "Рецепты")
        self.tabs.addTab(self.detectors, "Детекторы")
        self.tabs.addTab(self.settings, "Настройки камер и модуля")

        # Небольшие поля вокруг рабочей области: карточки «плавают» на фоне.
        tabs_host = QWidget()
        tabs_host.setObjectName("TabsHost")
        tabs_layout = QVBoxLayout(tabs_host)
        tabs_layout.setContentsMargins(em(0.9), em(0.25), em(0.9), em(0.8))
        tabs_layout.setSpacing(0)
        tabs_layout.addWidget(self.tabs)
        layout.addWidget(tabs_host, 1)

        self.setCentralWidget(central)

        self.home.streamsChanged.connect(self.header.set_streams)
        self.settings.moduleConnected.connect(self.header.set_module_connected)
        self.settings.moduleConnected.connect(self.home.set_module_connected)
        self.header.exit_button.clicked.connect(self.close)

        # Размер окна — доля доступного экрана, а не абсолютные пиксели.
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(int(available.width() * 0.95), int(available.height() * 0.95))
            frame = self.frameGeometry()
            frame.moveCenter(available.center())
            self.move(frame.topLeft())

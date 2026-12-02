"""Вкладка «Настройки камер и модуля»."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import em
from ..widgets import (
    CameraSettingsCard,
    SectionPanel,
    button,
    checkbox,
    combo,
    form_grid,
    muted,
    restyle,
    separator,
    spin,
)

CAMERAS = [
    "Верхняя камера 1",
    "Верхняя камера 2",
    "Боковая камера 1",
    "Боковая камера 2",
    "Боковая камера 3",
    "Боковая камера 4",
]


class SettingsPage(QWidget):
    moduleConnected = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        self._module_connected = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Слева — шесть карточек камер в сетке 3 × 2
        # ------------------------------------------------------------------
        cameras_panel = SectionPanel("Настройки камер")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.45))
        grid.setVerticalSpacing(em(0.45))
        for index, camera in enumerate(CAMERAS):
            grid.addWidget(CameraSettingsCard(camera), index // 3, index % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        for row in range(2):
            grid.setRowStretch(row, 1)
        scroll.setWidget(grid_host)
        cameras_panel.body.addWidget(scroll)

        # ------------------------------------------------------------------
        # Справа — модуль отбраковки и сохранение изображений
        # ------------------------------------------------------------------
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(em(0.45))
        right_layout.addWidget(self._build_module_panel(), 3)
        right_layout.addWidget(self._build_save_panel(), 2)

        root.addWidget(cameras_panel, 62)
        root.addWidget(right, 38)

    # ------------------------------------------------------------------
    # Модуль отбраковки
    # ------------------------------------------------------------------
    def _build_module_panel(self) -> SectionPanel:
        panel = SectionPanel("Модуль отбраковки (ПР-205)")

        profile_row = QHBoxLayout()
        profile_row.setSpacing(em(0.45))
        profile_row.addWidget(QLabel("Профиль настроек:"))
        profile_row.addWidget(combo(["settings_1", "settings_2", "settings_3"]))
        profile_row.addWidget(QLabel("Название:"))
        profile_row.addWidget(QLineEdit("Линия 1"), 1)
        profile_row.addWidget(button("Сохранить"))
        panel.body.addLayout(profile_row)

        connection_row = QHBoxLayout()
        connection_row.setSpacing(em(0.45))
        connection_row.addWidget(QLabel("IP-адрес:"))
        connection_row.addWidget(QLineEdit("192.168.1.10"), 1)
        connection_row.addWidget(QLabel("Порт:"))
        connection_row.addWidget(spin(502, 1, 65535))
        self.connect_button = button("Подключиться")
        connection_row.addWidget(self.connect_button)
        self.module_state = muted("Не подключён")
        connection_row.addWidget(self.module_state)
        panel.body.addLayout(connection_row)

        panel.body.addWidget(separator())

        form = form_grid()
        form.addWidget(QLabel("Камера"), 0, 0)
        form.addWidget(combo(CAMERAS), 0, 1)
        form.addWidget(QLabel("Время отбраковки, мс:"), 1, 0)
        form.addWidget(spin(100, 0, 100000), 1, 1)
        form.addWidget(QLabel("Включить отбраковку:"), 2, 0)
        form.addWidget(checkbox("", True), 2, 1, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(QLabel("Включить звуковой сигнал"), 3, 0)
        form.addWidget(checkbox(""), 3, 1, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(QLabel("Расстояние датчик → камера, мм:"), 4, 0)
        form.addWidget(spin(250, 0, 100000), 4, 1)
        form.addWidget(QLabel("Расстояние датчик → отбраковщик, мм:"), 5, 0)
        form.addWidget(spin(450, 0, 100000), 5, 1)
        panel.body.addLayout(form)

        apply_button = button("Применить настройки модуля", "dark")
        apply_button.setMinimumHeight(em(1.9))
        panel.body.addWidget(apply_button)
        panel.body.addStretch(1)

        self.connect_button.clicked.connect(self._toggle_module)
        return panel

    def _toggle_module(self) -> None:
        self._module_connected = not self._module_connected
        self.connect_button.setText("Отключиться" if self._module_connected else "Подключиться")
        self.module_state.setText("Подключён" if self._module_connected else "Не подключён")
        self.module_state.setObjectName("OkText" if self._module_connected else "Muted")
        restyle(self.module_state)
        self.moduleConnected.emit(self._module_connected)

    # ------------------------------------------------------------------
    # Сохранение изображений
    # ------------------------------------------------------------------
    def _build_save_panel(self) -> SectionPanel:
        panel = SectionPanel("Сохранение изображений")
        form = form_grid()

        form.addWidget(QLabel("Камера"), 0, 0)
        form.addWidget(combo(CAMERAS), 0, 1)
        form.addWidget(QLabel("Цикл сохранения кадров:"), 1, 0)
        form.addWidget(spin(100, 0, 100000), 1, 1)
        form.addWidget(QLabel("Какие сохранять"), 2, 0)

        checks = QVBoxLayout()
        checks.setContentsMargins(0, 0, 0, 0)
        checks.setSpacing(em(0.2))
        checks.addWidget(checkbox("Сохранять изображения ОК"))
        checks.addWidget(checkbox("Сохранять изображения NG", True))
        form.addLayout(checks, 2, 1)

        form.addWidget(QLabel("Базовая папка сохранения:"), 3, 0)
        form.addWidget(QLineEdit("D:\\CapWatcher\\Images"), 3, 1)

        panel.body.addLayout(form)
        panel.body.addStretch(1)
        return panel

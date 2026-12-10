"""Администрирование назначений физических камер."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QMessageBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from Enums import CAMERA_TYPES, CameraKind
from Settings import LocalConfig

from ..theme import em
from ..widgets import SectionPanel, button, combo
from ..camera_service import CameraManager


class CameraAdminPage(QWidget):
    """Связывает обнаруженные серийные номера с логическими камерами."""

    def __init__(self, config: LocalConfig, camera_manager: CameraManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.camera_manager = camera_manager
        self.has_pending_changes = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        panel = SectionPanel("Администрирование камер")
        self.table = QTableWidget(0, 3)
        self.table.setObjectName("ParametersTable")
        self.table.setHorizontalHeaderLabels(["Камера", "Серийный номер", "Тип"])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setShowGrid(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        vertical = self.table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vertical.setMinimumSectionSize(em(2.4))
        vertical.setDefaultSectionSize(em(2.4))
        self.table.horizontalHeader().setStretchLastSection(True)
        for column in range(3):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        panel.body.addWidget(self.table, 1)

        controls = QHBoxLayout()
        self.serial_combo = combo([])
        self.serial_combo.setObjectName("WhiteCombo")
        self.kind_combo = combo(["Верхняя", "Боковая"])
        self.kind_combo.setObjectName("WhiteCombo")
        controls.addWidget(QLabel("Незанятая камера:"))
        controls.addWidget(self.serial_combo, 2)
        controls.addWidget(QLabel("Тип:"))
        controls.addWidget(self.kind_combo, 1)
        add_button = button("Добавить камеру")
        add_button.clicked.connect(self._add_camera)
        controls.addWidget(add_button)
        remove_button = button("Удалить выбранную", "secondary")
        remove_button.clicked.connect(self._remove_camera)
        controls.addWidget(remove_button)
        refresh_button = button("Обновить список")
        refresh_button.clicked.connect(self.refresh)
        controls.addWidget(refresh_button)
        panel.body.addLayout(controls)

        self.note = QLabel("После изменения состава камер перезапустите программу, чтобы обновить все страницы и обработчики.")
        self.note.setWordWrap(True)
        panel.body.addWidget(self.note)
        root.addWidget(panel, 1)
        self.refresh()

    def refresh(self) -> None:
        self.camera_manager.refresh()
        self._refresh_assignments()

    def _refresh_assignments(self) -> None:
        assignments = self.config.camera_assignments
        self.table.setRowCount(len(assignments))
        for row, (camera, serial) in enumerate(assignments):
            for column, value in enumerate((
                camera.label,
                serial,
                "Верхняя" if camera.kind is CameraKind.TOP else "Боковая",
            )):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        current = self.serial_combo.currentData()
        self.serial_combo.clear()
        for serial in self.camera_manager.available_serials():
            self.serial_combo.addItem(serial, serial)
        index = self.serial_combo.findData(current)
        if index >= 0:
            self.serial_combo.setCurrentIndex(index)

    def _add_camera(self) -> None:
        serial = self.serial_combo.currentData()
        if not serial:
            QMessageBox.information(self, "Администрирование камер", "Нет обнаруженных незанятых камер. Подключите камеру и обновите список.")
            return
        kind = CameraKind.TOP if self.kind_combo.currentIndex() == 0 else CameraKind.SIDE
        try:
            self.config.add_camera(serial, kind)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Администрирование камер", str(exc))
            return
        self.has_pending_changes = True
        self._refresh_assignments()

    def _remove_camera(self) -> None:
        row = self.table.currentRow()
        assignments = self.config.camera_assignments
        if row < 0 or row >= len(assignments):
            QMessageBox.information(self, "Администрирование камер", "Выберите камеру в таблице.")
            return
        if len(assignments) <= 1:
            QMessageBox.information(self, "Администрирование камер", "В системе должна остаться хотя бы одна камера.")
            return
        camera, _serial = assignments[row]
        if QMessageBox.question(self, "Удалить камеру", f"Удалить назначение «{camera.label}»? Выбранные для неё рецепт и настройки будут забыты.") != QMessageBox.StandardButton.Yes:
            return
        self.config.remove_camera(camera)
        self.has_pending_changes = True
        self._refresh_assignments()

"""Быстрая настройка детекторов на главной странице."""
from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Settings import (
    CAMERA_TYPES,
    DEFAULT_CAMERA,
    CameraType,
    DefectType,
    DetectorSettings,
    DetectorSettingsRepository,
)

from ..theme import em
from ..widgets import WheelSafeComboBox, dspin, spin

logger = logging.getLogger("CapWatcher.Detectors.QuickSetup")


def _param_table(rows: list[tuple[str, QWidget]]) -> QTableWidget:
    table = QTableWidget(len(rows), 2)
    table.setHorizontalHeaderLabels(["Тип параметра", "Значение параметра"])
    table.setObjectName("ResultsTable")
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    table.setMinimumHeight(0)

    header = table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    header.setHighlightSections(False)

    vertical = table.verticalHeader()
    vertical.setVisible(False)
    vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    vertical.setMinimumSectionSize(em(1.4))
    vertical.setDefaultSectionSize(em(1.8))

    for row, (label, widget) in enumerate(rows):
        name_item = QTableWidgetItem(label)
        name_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        table.setItem(row, 0, name_item)

        widget.setMinimumWidth(0)
        widget.setMaximumHeight(em(1.6))
        widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        holder = QWidget()
        holder.setObjectName("TableCell")
        cell = QHBoxLayout(holder)
        cell.setContentsMargins(em(0.3), em(0.1), em(0.3), em(0.1))
        cell.setSpacing(0)
        cell.addWidget(widget)
        table.setCellWidget(row, 1, holder)

    return table


class QuickDetectorSetup(QWidget):
    """Выбор камеры и компактные параметры её текущих настроек детекторов."""

    settingsSaved = Signal(object, str)

    def __init__(
        self,
        repo: DetectorSettingsRepository,
        current_name_provider: Callable[[CameraType], str | None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self._current_name_provider = current_name_provider

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.3))

        camera_row = QHBoxLayout()
        camera_row.setContentsMargins(0, 0, 0, 0)
        camera_row.setSpacing(em(0.35))
        camera_row.addWidget(QLabel("Камера:"))

        self.camera_combo = WheelSafeComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(11))
        self.camera_combo.currentIndexChanged.connect(lambda _index: self.refresh())
        camera_row.addWidget(self.camera_combo)
        camera_row.addStretch(1)
        layout.addLayout(camera_row)

        detector_row = QHBoxLayout()
        detector_row.setContentsMargins(0, 0, 0, 0)
        detector_row.setSpacing(em(0.35))
        detector_row.addWidget(QLabel("Детектор:"))

        self.detector_combo = WheelSafeComboBox()
        self.detector_combo.setObjectName("WhiteCombo")
        self.detector_combo.setMinimumWidth(em(11))
        self.detector_combo.addItems([d.label for d in DefectType])
        detector_row.addWidget(self.detector_combo)
        detector_row.addStretch(1)
        layout.addLayout(detector_row)

        self.ovality_threshold = dspin(0.96, 0.0, 1.0, 3, 0.001)
        self.inclusion_radius = dspin(0.95, 0.0, 1.0, 3, 0.001)
        self.inclusion_min_area = spin(10, 0, 1_000_000)
        self.inclusion_max_area = spin(1000, 0, 1_000_000)
        self.inclusion_roundness = dspin(0.5, 0.0, 1.0, 3, 0.01)
        self.inpaint_min_area = spin(10, 0, 1_000_000)
        self.inpaint_white = spin(200, 1, 255)
        self.obloy_offset = dspin(5.0, 0.0, 9999.0, 2, 0.1)
        self.obloy_min_area = spin(10, 0, 1_000_000)
        self.underfill_radius = dspin(0.8, 0.0, 1.0, 3, 0.001)
        self.underfill_corrugations = spin(48, 0, 999)

        self.detector_stack = QStackedWidget()
        self.detector_stack.addWidget(self._ovality_tab())
        self.detector_stack.addWidget(self._inclusion_tab())
        self.detector_stack.addWidget(self._inpaint_tab())
        self.detector_stack.addWidget(self._obloy_tab())
        self.detector_stack.addWidget(self._underfill_tab())
        self.detector_combo.currentIndexChanged.connect(
            self.detector_stack.setCurrentIndex
        )
        layout.addWidget(self.detector_stack, 1)

        for widget in (
            self.ovality_threshold,
            self.inclusion_radius,
            self.inclusion_min_area,
            self.inclusion_max_area,
            self.inclusion_roundness,
            self.inpaint_min_area,
            self.inpaint_white,
            self.obloy_offset,
            self.obloy_min_area,
            self.underfill_radius,
            self.underfill_corrugations,
        ):
            widget.valueChanged.connect(lambda *_args: self._save_changes())

        self.refresh()

    def _wrap_tab(self, table: QTableWidget) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, em(0.25), 0, 0)
        layout.setSpacing(0)
        layout.addWidget(table, 1)
        return tab

    def _ovality_tab(self) -> QWidget:
        return self._wrap_tab(
            _param_table(
                [("Коэффициент овальности:", self.ovality_threshold)]
            )
        )

    def _inclusion_tab(self) -> QWidget:
        return self._wrap_tab(
            _param_table(
                [
                    ("Коэффициент от радиуса крышки:", self.inclusion_radius),
                    ("Минимальная площадь вкрапления:", self.inclusion_min_area),
                    ("Максимальная площадь вкрапления:", self.inclusion_max_area),
                    ("Коэффициент округлости вкраплений:", self.inclusion_roundness),
                ]
            )
        )

    def _inpaint_tab(self) -> QWidget:
        return self._wrap_tab(
            _param_table(
                [
                    ("Минимальная площадь непрокраса:", self.inpaint_min_area),
                    ("Близость к белому (от 1 до 255):", self.inpaint_white),
                ]
            )
        )

    def _obloy_tab(self) -> QWidget:
        return self._wrap_tab(
            _param_table(
                [
                    ("Смещение от контура крышки:", self.obloy_offset),
                    ("Минимальная площадь облоя:", self.obloy_min_area),
                ]
            )
        )

    def _underfill_tab(self) -> QWidget:
        return self._wrap_tab(
            _param_table(
                [
                    ("Часть радиуса для обрезки коронки:", self.underfill_radius),
                    ("Количество зубцов на коронке:", self.underfill_corrugations),
                ]
            )
        )

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else (
            CAMERA_TYPES[0] if CAMERA_TYPES else DEFAULT_CAMERA
        )

    def _settings_for_camera(self, camera: CameraType) -> DetectorSettings:
        name = self._current_name_provider(camera)
        if name:
            try:
                return self.repo.load(camera, name)
            except Exception:
                pass
        settings = self.repo.list_for_camera(camera)
        if settings:
            return settings[0]
        return DetectorSettings(camera_type=camera)

    def _update(self, block, setter) -> None:
        block.blockSignals(True)
        setter()
        block.blockSignals(False)

    def refresh(self) -> None:
        settings = self._settings_for_camera(self._current_camera())

        self._update(
            self.ovality_threshold,
            lambda: self.ovality_threshold.setValue(settings.ovality.ovality_threshold),
        )

        self._update(
            self.inclusion_radius,
            lambda: self.inclusion_radius.setValue(
                settings.inclusion.coef_cap_radius_inclusion
            ),
        )
        self._update(
            self.inclusion_min_area,
            lambda: self.inclusion_min_area.setValue(
                int(settings.inclusion.min_area_inclusion)
            ),
        )
        self._update(
            self.inclusion_max_area,
            lambda: self.inclusion_max_area.setValue(
                int(settings.inclusion.max_area_inclusion)
            ),
        )
        self._update(
            self.inclusion_roundness,
            lambda: self.inclusion_roundness.setValue(
                settings.inclusion.inclusion_threshold
            ),
        )

        self._update(
            self.inpaint_min_area,
            lambda: self.inpaint_min_area.setValue(
                int(settings.paint.min_area_inpaint_defect)
            ),
        )
        self._update(
            self.inpaint_white,
            lambda: self.inpaint_white.setValue(
                int(settings.paint.min_inpaint_white_threshold)
            ),
        )

        self._update(
            self.obloy_offset,
            lambda: self.obloy_offset.setValue(settings.obloy.cap_flash_offset),
        )
        self._update(
            self.obloy_min_area,
            lambda: self.obloy_min_area.setValue(int(settings.obloy.min_area_obloy)),
        )

        self._update(
            self.underfill_radius,
            lambda: self.underfill_radius.setValue(
                settings.underfill.coef_cap_radius_under_fill
            ),
        )
        self._update(
            self.underfill_corrugations,
            lambda: self.underfill_corrugations.setValue(
                int(settings.underfill.corrugations_count_for_under_fill)
            ),
        )

    def _save_changes(self) -> None:
        camera = self._current_camera()
        if not self._current_name_provider(camera):
            return
        try:
            settings = self._settings_for_camera(camera)
            settings.ovality.ovality_threshold = self.ovality_threshold.value()
            settings.inclusion.coef_cap_radius_inclusion = (
                self.inclusion_radius.value()
            )
            settings.inclusion.min_area_inclusion = self.inclusion_min_area.value()
            settings.inclusion.max_area_inclusion = self.inclusion_max_area.value()
            settings.inclusion.inclusion_threshold = self.inclusion_roundness.value()
            settings.paint.min_area_inpaint_defect = self.inpaint_min_area.value()
            settings.paint.min_inpaint_white_threshold = self.inpaint_white.value()
            settings.obloy.cap_flash_offset = self.obloy_offset.value()
            settings.obloy.min_area_obloy = self.obloy_min_area.value()
            settings.underfill.coef_cap_radius_under_fill = self.underfill_radius.value()
            settings.underfill.corrugations_count_for_under_fill = (
                self.underfill_corrugations.value()
            )
            self.repo.save(settings)
            logger.info(
                "Обновлена быстрая настройка детекторов %s для камеры %s",
                settings.name,
                camera.label,
            )
            self.settingsSaved.emit(camera, settings.name)
        except Exception:
            logger.exception(
                "Не удалось сохранить быструю настройку детекторов для камеры %s",
                camera.label,
            )

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()

"""Быстрая настройка детекторов на главной странице."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from Settings import (
    CAMERA_TYPES,
    CameraType,
    DetectorSettings,
    DetectorSettingsRepository,
)

from ..theme import em
from ..widgets import dspin, spin


class DetectorParamCard(QFrame):
    """Компактный блок параметров одного детектора."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("StageCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(em(0.25), em(0.15), em(0.25), em(0.15))
        outer.setSpacing(em(0.15))

        self.title = QLabel(title)
        self.title.setObjectName("Caption")
        self.title.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.title.setWordWrap(True)
        outer.addWidget(self.title)

        self.body = QGridLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setHorizontalSpacing(em(0.2))
        self.body.setVerticalSpacing(em(0.1))
        self.body.setColumnStretch(0, 1)
        self.body.setColumnStretch(1, 1)
        outer.addLayout(self.body, 1)
        self._next_row = 0

    def add_param(
        self,
        label: str,
        widget: QWidget,
        column: int | None = None,
        row: int | None = None,
    ) -> None:
        host = QWidget()
        host.setMinimumWidth(0)
        host.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.03))

        caption = QLabel(label)
        caption.setObjectName("ParamLabel")
        caption.setWordWrap(True)
        caption.setMinimumWidth(0)
        caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        caption.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        layout.addWidget(caption)

        widget.setMinimumWidth(0)
        widget.setMaximumHeight(em(1.6))
        widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout.addWidget(widget)

        if column is None:
            self.body.addWidget(host, self._next_row, 0, 1, 2)
            self._next_row += 1
            self.body.setRowStretch(self._next_row, 1)
        else:
            self.body.addWidget(host, row or 0, column)
            self.body.setRowStretch((row or 0) + 1, 1)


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

        self.camera_combo = QComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(11))
        self.camera_combo.currentIndexChanged.connect(lambda _index: self.refresh())
        camera_row.addWidget(self.camera_combo)
        camera_row.addStretch(1)
        layout.addLayout(camera_row)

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

        self.detector_tabs = QTabWidget()
        self.detector_tabs.setObjectName("CompactTabs")
        self.detector_tabs.setDocumentMode(True)
        self.detector_tabs.setUsesScrollButtons(True)
        self.detector_tabs.addTab(
            self._color_tab(), "Бесцветная / цветная крышка"
        )
        self.detector_tabs.addTab(self._black_tab(), "Чёрная крышка")
        layout.addWidget(self.detector_tabs, 1)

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

    def _color_tab(self) -> QWidget:
        tab = QWidget()
        columns = QHBoxLayout(tab)
        columns.setContentsMargins(0, em(0.25), 0, 0)
        columns.setSpacing(em(0.4))

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(em(0.4))

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(em(0.4))

        ovality = DetectorParamCard("Овальность")
        ovality.add_param("Коэффициент овальности:", self.ovality_threshold)
        left.addWidget(ovality, 1)

        inclusion = DetectorParamCard("Вкрапления")
        inclusion.add_param(
            "Коэффициент от радиуса крышки:", self.inclusion_radius, 0, 0
        )
        inclusion.add_param(
            "Минимальная площадь вкрапления:", self.inclusion_min_area, 1, 0
        )
        inclusion.add_param(
            "Максимальная площадь вкрапления:", self.inclusion_max_area, 0, 1
        )
        inclusion.add_param(
            "Коэффициент округлости вкраплений:", self.inclusion_roundness, 1, 1
        )
        right.addWidget(inclusion, 1)

        inpaint = DetectorParamCard("Непрокрас")
        inpaint.add_param("Минимальная площадь непрокраса:", self.inpaint_min_area)
        inpaint.add_param("Близость к белому (от 1 до 255):", self.inpaint_white)
        right.addWidget(inpaint, 1)

        columns.addLayout(left, 1)
        columns.addLayout(right, 1)
        return tab

    def _black_tab(self) -> QWidget:
        tab = QWidget()
        columns = QHBoxLayout(tab)
        columns.setContentsMargins(0, em(0.25), 0, 0)
        columns.setSpacing(em(0.4))

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(em(0.4))

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(em(0.4))

        obloy = DetectorParamCard("Облой")
        obloy.add_param("Смещение от контура крышки:", self.obloy_offset)
        obloy.add_param("Минимальная площадь облоя:", self.obloy_min_area)
        left.addWidget(obloy, 1)

        underfill = DetectorParamCard("Недолив")
        underfill.add_param(
            "Часть радиуса для обрезки коронки:", self.underfill_radius
        )
        underfill.add_param(
            "Количество зубцов на коронке:", self.underfill_corrugations
        )
        right.addWidget(underfill, 1)

        columns.addLayout(left, 1)
        columns.addLayout(right, 1)
        return tab

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else CAMERA_TYPES[0]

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
            self.settingsSaved.emit(camera, settings.name)
        except Exception:
            pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()

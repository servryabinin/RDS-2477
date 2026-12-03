from __future__ import annotations

import cv2
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ImageProcessing.DefectProcessor import CapInclusionDefectUtils, InclusionDefectSettings

from ...theme import em
from ...widgets import dspin, spin
from .common import (
    ADAPTIVE_THRESHOLD_TYPES, MORPH_SHAPES, MORPH_TYPES, THRESHOLD_TYPES,
    BaseDefectDialog, DefectStatus, StageTile, combo_value, enum_combo, set_status, status_label,
)


def _row(label: str, widget: QWidget) -> QWidget:
    host = QWidget()
    lay = QHBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(em(0.3))
    lbl = QLabel(label)
    lbl.setWordWrap(True)
    lay.addWidget(lbl, 1)
    lay.addWidget(widget, 1)
    return host


def _param_panel(rows: list[tuple[str, QWidget]]) -> QWidget:
    host = QWidget()
    lay = QVBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(em(0.2))
    for label, widget in rows:
        lay.addWidget(_row(label, widget))
    lay.addStretch(1)
    return host


class InclusionDialog(BaseDefectDialog):
    def __init__(self, settings: InclusionDefectSettings, **kwargs) -> None:
        self.coef_radius = dspin(settings.coef_cap_radius_inclusion, 0.0, 1.0, 3, 0.01)
        self.adaptive_type = enum_combo(ADAPTIVE_THRESHOLD_TYPES, settings.adaptive_type)
        self.threshold_type = enum_combo(THRESHOLD_TYPES, settings.threshold_type)
        self.block_size = spin(settings.block_size, 3, 999)
        self.c_val = dspin(settings.c, -255.0, 255.0, 2, 0.1)
        self.morph_type = enum_combo(MORPH_TYPES, settings.morph_type)
        self.morph_shape = enum_combo(MORPH_SHAPES, settings.morph_shape)
        self.kernel_size = spin(settings.kernel_size, 1, 99)
        self.iterations = spin(settings.morph_iterations, 1, 99)
        self.min_area = spin(int(settings.min_area_inclusion), 0, 1_000_000)
        self.max_area = spin(int(settings.max_area_inclusion), 0, 1_000_000)
        self.incl_threshold = dspin(settings.inclusion_threshold, 0.0, 1.0, 3, 0.01)
        super().__init__("Настройка параметров вкраплений", **kwargs)

        for w in [self.coef_radius, self.adaptive_type, self.threshold_type, self.block_size, self.c_val,
                  self.morph_type, self.morph_shape, self.kernel_size, self.iterations,
                  self.min_area, self.max_area, self.incl_threshold]:
            self._connect(w)
        self._build()
        self.run_pipeline()

    def _connect(self, w):
        if hasattr(w, "valueChanged"):
            w.valueChanged.connect(lambda *_: self.run_pipeline())
        else:
            w.currentIndexChanged.connect(lambda *_: self.run_pipeline())

    def _build(self):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.35))
        grid.setVerticalSpacing(em(0.35))

        self.t_original = StageTile("Оригинал")
        self.t_region = StageTile("Регион", _param_panel([("Коэффициент от радиуса крышки:", self.coef_radius)]))
        self.t_binary = StageTile("Адаптивная бинаризация", _param_panel([
            ("Тип алгоритма:", self.adaptive_type), ("Тип бинаризации:", self.threshold_type),
            ("Размер окна:", self.block_size), ("Сдвиг фильтра:", self.c_val),
        ]))
        self.t_morph = StageTile("Морфология", _param_panel([
            ("Тип морфологии:", self.morph_type), ("Размер ядра:", self.kernel_size),
            ("Тип структурирующего элемента:", self.morph_shape), ("Количество итераций:", self.iterations),
        ]))
        self.t_limits = StageTile("Ограничения размеров вкраплений", _param_panel([
            ("Минимальная площадь вкрапления:", self.min_area), ("Максимальная площадь вкрапления:", self.max_area),
            ("Коэффициент округлости вкраплений:", self.incl_threshold),
        ]))
        self.t_result = StageTile("Итог")
        self.result_label = status_label()
        self.t_result.image.hide()
        self.t_result.layout().addWidget(self.result_label, 1)

        tiles = [self.t_original, self.t_region, self.t_binary, self.t_morph, self.t_limits, self.t_result]
        for col, t in enumerate(tiles):
            grid.addWidget(t, 0, col)
            grid.setColumnStretch(col, 1)
        grid.setRowStretch(0, 1)
        self.content.addLayout(grid, 1)

    def collect_settings(self) -> InclusionDefectSettings:
        return InclusionDefectSettings(
            coef_cap_radius_inclusion=float(self.coef_radius.value()),
            adaptive_type=combo_value(self.adaptive_type, cv2.ADAPTIVE_THRESH_MEAN_C),
            threshold_type=combo_value(self.threshold_type, cv2.THRESH_BINARY_INV),
            block_size=int(self.block_size.value()),
            c=float(self.c_val.value()),
            morph_shape=combo_value(self.morph_shape, cv2.MORPH_ELLIPSE),
            morph_type=combo_value(self.morph_type, cv2.MORPH_OPEN),
            kernel_size=int(self.kernel_size.value()),
            morph_iterations=int(self.iterations.value()),
            min_area_inclusion=float(self.min_area.value()),
            max_area_inclusion=float(self.max_area.value()),
            inclusion_threshold=float(self.incl_threshold.value()),
        )

    def apply_settings(self, settings: InclusionDefectSettings) -> None:
        pass  # set in init

    def run_pipeline(self) -> None:
        if self.source_bgr is None or self.contour is None or len(self.contour) < 5:
            self.t_original.set_image(self.source_bgr)
            for t in [self.t_region, self.t_binary, self.t_morph, self.t_limits]:
                t.set_image(None)
            set_status(self.result_label, DefectStatus.NONE)
            return
        utils = CapInclusionDefectUtils(self.collect_settings())
        gray = cv2.cvtColor(self.source_bgr, cv2.COLOR_BGR2GRAY)
        area_view = self.source_bgr.copy()
        utils.draw_search_area(area_view, self.contour)
        binary = utils.adaptive_binarize_step(gray, self.contour)
        morph = utils.morphology_step(binary)
        contour_view = self.source_bgr.copy()
        is_defect = utils.detect_inclusions_step(morph, contour_view, None)

        self.t_original.set_image(self.source_bgr)
        self.t_region.set_image(area_view)
        self.t_binary.set_image(binary)
        self.t_morph.set_image(morph)
        self.t_limits.set_image(contour_view)
        set_status(self.result_label, DefectStatus.NG if is_defect else DefectStatus.OK)

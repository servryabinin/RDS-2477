from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ImageProcessing.DefectProcessor import CapObloyDefectUtils, ObloyDefectSettings

from ...theme import em
from ...widgets import dspin, spin
from .common import (
    MORPH_SHAPES, MORPH_TYPES, BaseDefectDialog, DefectStatus, StageTile, combo_value, enum_combo, set_status, status_label,
)


def _param_panel(rows):
    host = QWidget()
    lay = QVBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(em(0.2))
    for label, widget in rows:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(em(0.3))
        lbl = QLabel(label)
        lbl.setWordWrap(True)
        row.addWidget(lbl, 1)
        row.addWidget(widget, 1)
        w = QWidget(); w.setLayout(row)
        lay.addWidget(w)
    lay.addStretch(1)
    return host


class ObloyDialog(BaseDefectDialog):
    def __init__(self, settings: ObloyDefectSettings, **kwargs) -> None:
        self.offset = dspin(settings.cap_flash_offset, 0.0, 999.0, 2, 0.1)
        self.noise_area = dspin(settings.noise_contour_area, 0.0, 1_000_000.0, 2, 1.0)
        self.morph_type = enum_combo(MORPH_TYPES, settings.morph_type)
        self.kernel = spin(settings.kernel_size, 1, 99)
        self.morph_shape = enum_combo(MORPH_SHAPES, settings.morph_shape)
        self.iterations = spin(settings.morph_iterations, 1, 99)
        self.min_area = dspin(settings.min_area_obloy, 0.0, 1_000_000.0, 2, 1.0)
        super().__init__("Настройка параметров облоя", **kwargs)
        for w in [self.offset, self.noise_area, self.morph_type, self.kernel, self.morph_shape, self.iterations, self.min_area]:
            (w.valueChanged if hasattr(w, "valueChanged") else w.currentIndexChanged).connect(lambda *_: self.run_pipeline())
        self._build()
        self.resize(em(140), em(52))
        self.run_pipeline()

    def _build(self):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.3))
        grid.setVerticalSpacing(em(0.3))

        self.t_original = StageTile("Оригинал")
        self.t_zone = StageTile("Определение зоны анализа", _param_panel([("Смещение от контура крышки:", self.offset)]))
        self.t_mask = StageTile("Маска крышки")
        self.t_blur = StageTile("Предполагаемый облой")
        self.t_filtered = StageTile("Фильтрация шума в зоне поиска", _param_panel([("Площадь шума:", self.noise_area)]))
        self.t_morph = StageTile("Морфология", _param_panel([
            ("Тип морфологии:", self.morph_type), ("Размер ядра:", self.kernel),
            ("Тип структурирующего элемента:", self.morph_shape), ("Количество итераций:", self.iterations),
        ]))
        self.t_limits = StageTile("Ограничения размеров облоя", _param_panel([("Минимальный размер облоя:", self.min_area)]))
        self.t_result = StageTile("Итог")
        self.result_label = status_label()
        self.t_result.image.hide()
        self.t_result.layout().addWidget(self.result_label, 1)

        tiles = [self.t_original, self.t_zone, self.t_mask, self.t_blur, self.t_filtered, self.t_morph, self.t_limits, self.t_result]
        for col, t in enumerate(tiles):
            grid.addWidget(t, 0, col)
            grid.setColumnStretch(col, 1)
        grid.setRowStretch(0, 1)
        self.content.addLayout(grid, 1)

    def collect_settings(self) -> ObloyDefectSettings:
        return ObloyDefectSettings(
            cap_flash_offset=float(self.offset.value()),
            noise_contour_area=float(self.noise_area.value()),
            morph_shape=combo_value(self.morph_shape, cv2.MORPH_ELLIPSE),
            morph_type=combo_value(self.morph_type, cv2.MORPH_OPEN),
            kernel_size=int(self.kernel.value()),
            morph_iterations=int(self.iterations.value()),
            min_area_obloy=float(self.min_area.value()),
        )

    def apply_settings(self, settings: ObloyDefectSettings) -> None:
        pass

    def run_pipeline(self) -> None:
        if self.source_bgr is None or self.contour is None or len(self.contour) < 5 or self.contour_result is None:
            self.t_original.set_image(self.source_bgr)
            for t in [self.t_zone, self.t_mask, self.t_blur, self.t_filtered, self.t_morph, self.t_limits]:
                t.set_image(None)
            set_status(self.result_label, DefectStatus.NONE)
            return
        blur2 = self.contour_result.blur2
        if blur2 is None:
            self.t_original.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        utils = CapObloyDefectUtils(self.collect_settings())
        center = utils.compute_center(self.contour)
        radius = utils.compute_radius(self.contour, center)
        if radius <= 0:
            set_status(self.result_label, DefectStatus.NONE)
            return

        cap_mask = np.zeros(self.source_bgr.shape[:2], dtype=np.uint8)
        utils.create_cap_mask(cap_mask, self.source_bgr, center, radius)

        overlay = self.source_bgr.copy()
        blue = np.zeros_like(self.source_bgr); blue[:] = (255, 0, 0)
        mask_bool = cap_mask > 0
        overlay[mask_bool] = cv2.addWeighted(self.source_bgr, 0.65, blue, 0.35, 0)[mask_bool]

        and_result = utils.apply_cap_mask(cap_mask, blur2)
        filtered = utils.filter_noise(and_result)
        morph = utils.apply_morphology(filtered)
        valid = utils.analyze(morph)
        is_defect = utils.is_obloy_exist(valid)
        contour_view = self.source_bgr.copy()
        utils.draw_if_needed(is_defect, contour_view, valid)

        self.t_original.set_image(self.source_bgr)
        self.t_zone.set_image(overlay)
        self.t_mask.set_image(blur2)
        self.t_blur.set_image(and_result)
        self.t_filtered.set_image(filtered)
        self.t_morph.set_image(morph)
        self.t_limits.set_image(contour_view)
        set_status(self.result_label, DefectStatus.NG if is_defect else DefectStatus.OK)

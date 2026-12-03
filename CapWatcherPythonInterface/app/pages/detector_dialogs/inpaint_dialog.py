from __future__ import annotations

import cv2
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ImageProcessing.DefectProcessor import CapPaintDefectUtils, PaintDefectSettings

from ...theme import em
from ...widgets import dspin, spin
from .common import BaseDefectDialog, DefectStatus, StageTile, set_status, status_label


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
        w = QWidget()
        w.setLayout(row)
        lay.addWidget(w)
    lay.addStretch(1)
    return host


class InpaintDialog(BaseDefectDialog):
    def __init__(self, settings: PaintDefectSettings, **kwargs) -> None:
        self.s_min = dspin(settings.s_min, 0.0, 1.0, 2, 0.01)
        self.s_max = dspin(settings.s_max, 0.0, 1.0, 2, 0.01)
        self.v_min = dspin(settings.v_min, 0.0, 1.0, 2, 0.01)
        self.v_max = dspin(settings.v_max, 0.0, 1.0, 2, 0.01)
        self.min_area = spin(int(settings.min_area_inpaint_defect), 0, 1_000_000)
        self.white_thr = spin(int(settings.min_inpaint_white_threshold), 0, 255)
        super().__init__("Настройка параметров непрокраса", **kwargs)
        for w in [self.s_min, self.s_max, self.v_min, self.v_max, self.min_area, self.white_thr]:
            w.valueChanged.connect(lambda *_: self.run_pipeline())
        self._build()
        self.run_pipeline()

    def _build(self):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.35))
        grid.setVerticalSpacing(em(0.35))

        self.t_original = StageTile("Оригинал")
        self.t_channels = StageTile("Ограничение значений каналов", _param_panel([
            ("Мин. коэф. S-канала:", self.s_min), ("Макс. коэф. S-канала:", self.s_max),
            ("Мин. коэф. V-канала:", self.v_min), ("Макс. коэф. V-канала:", self.v_max),
        ]))
        self.t_mask = StageTile("Маска непрокраса")
        self.t_limits = StageTile("Ограничения характеристик непрокраса", _param_panel([
            ("Минимальная площадь непрокраса:", self.min_area),
            ("Близость к белому (от 1 до 255):", self.white_thr),
        ]))
        self.t_result = StageTile("Итог")
        self.result_label = status_label()
        self.t_result.image.hide()
        self.t_result.layout().addWidget(self.result_label, 1)

        for col, t in enumerate([self.t_original, self.t_channels, self.t_mask, self.t_limits, self.t_result]):
            grid.addWidget(t, 0, col)
            grid.setColumnStretch(col, 1)
        grid.setRowStretch(0, 1)
        self.content.addLayout(grid, 1)

    def collect_settings(self) -> PaintDefectSettings:
        return PaintDefectSettings(
            min_area_inpaint_defect=float(self.min_area.value()),
            min_inpaint_white_threshold=float(self.white_thr.value()),
            s_min=float(self.s_min.value()), s_max=float(self.s_max.value()),
            v_min=float(self.v_min.value()), v_max=float(self.v_max.value()),
        )

    def apply_settings(self, settings: PaintDefectSettings) -> None:
        pass

    def run_pipeline(self) -> None:
        if self.source_bgr is None or self.contour is None or len(self.contour) < 5:
            self.t_original.set_image(self.source_bgr)
            for t in [self.t_channels, self.t_mask, self.t_limits]:
                t.set_image(None)
            set_status(self.result_label, DefectStatus.NONE)
            return
        utils = CapPaintDefectUtils(self.collect_settings())
        white_mask = utils.create_white_mask_step(self.source_bgr, self.contour)
        masked = utils.create_masked_defects_step(white_mask, self.source_bgr, self.contour)
        contour_view = self.source_bgr.copy()
        is_defect = utils.draw_paint_defect_contours_step(masked, self.source_bgr, contour_view, None)

        self.t_original.set_image(self.source_bgr)
        self.t_channels.set_image(white_mask)
        self.t_mask.set_image(masked)
        self.t_limits.set_image(contour_view)
        set_status(self.result_label, DefectStatus.NG if is_defect else DefectStatus.OK)

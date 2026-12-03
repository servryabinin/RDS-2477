from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ImageProcessing.DefectProcessor import CapOvalityDefectUtils, OvalityDefectSettings

from ...theme import em
from ...widgets import dspin
from .common import BaseDefectDialog, StageTile, set_status, status_label, DefectStatus


class OvalityDialog(BaseDefectDialog):
    def __init__(self, settings: OvalityDefectSettings, **kwargs) -> None:
        self.threshold = dspin(settings.ovality_threshold, 0.0, 1.0, 3, 0.001)
        super().__init__("Настройка параметров овальности", **kwargs)
        self.threshold.valueChanged.connect(lambda *_: self.run_pipeline())
        self._build()
        self.apply_settings(settings)
        self.run_pipeline()

    def _build(self) -> None:
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.4))
        grid.setVerticalSpacing(em(0.4))

        self.original_tile = StageTile("Оригинал")
        self.coef_tile = StageTile("Оценка овальности", self._param_panel("Коэффициент овальности:", self.threshold))
        self.result_tile = StageTile("Итог")
        self.result_label = status_label()
        self.result_tile.image.hide()
        self.result_tile.layout().addWidget(self.result_label, 1)

        for col, tile in enumerate([self.original_tile, self.coef_tile, self.result_tile]):
            grid.addWidget(tile, 0, col)
            grid.setColumnStretch(col, 1)
        grid.setRowStretch(0, 1)
        self.content.addLayout(grid, 1)

    @staticmethod
    def _param_panel(label: str, widget: QWidget) -> QWidget:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(em(0.3))
        lbl = QLabel(label)
        row.addWidget(lbl, 1)
        row.addWidget(widget, 1)
        return host

    def collect_settings(self) -> OvalityDefectSettings:
        return OvalityDefectSettings(ovality_threshold=float(self.threshold.value()))

    def apply_settings(self, settings: OvalityDefectSettings) -> None:
        self.threshold.blockSignals(True)
        self.threshold.setValue(settings.ovality_threshold)
        self.threshold.blockSignals(False)

    def run_pipeline(self) -> None:
        if self.source_bgr is None or self.contour is None or len(self.contour) < 5:
            self.original_tile.set_image(self.source_bgr)
            self.coef_tile.set_image(None)
            set_status(self.result_label, DefectStatus.NONE)
            return
        utils = CapOvalityDefectUtils(self.collect_settings())
        draw = self.source_bgr.copy()
        is_oval = utils.check_ovality(None, self.source_bgr, draw, None, self.contour)
        self.original_tile.set_image(self.source_bgr)
        self.coef_tile.set_image(draw)
        set_status(self.result_label, DefectStatus.NG if is_oval else DefectStatus.OK)

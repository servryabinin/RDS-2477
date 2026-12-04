from __future__ import annotations

from PySide6.QtWidgets import QGridLayout

from ImageProcessing.DefectProcessor import CapOvalityDefectUtils, OvalityDefectSettings

from ...theme import em
from ...widgets import dspin
from .common import BaseDefectDialog, DefectStatus, StageTile, set_status, status_label


class OvalityDialog(BaseDefectDialog):
    def __init__(self, settings: OvalityDefectSettings, **kwargs) -> None:
        self.threshold = dspin(settings.ovality_threshold, 0.0, 1.0, 3, 0.001)
        super().__init__("Настройка параметров овальности", **kwargs)
        self.threshold.valueChanged.connect(lambda *_: self.run_pipeline())
        self._build()
        self.apply_settings(settings)
        self.run_pipeline()

    def _build(self) -> None:
        max_rows = 1
        image_height = 18.0

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.3))
        grid.setVerticalSpacing(em(0.3))

        self.original_tile = StageTile(
            "Оригинал", param_rows=max_rows, image_height_em=image_height
        )
        self.coef_tile = StageTile(
            "Оценка овальности",
            params=[("Коэффициент овальности:", self.threshold)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.result_label = status_label()
        self.result_tile = StageTile(
            "Итог",
            param_rows=max_rows,
            bottom_widget=self.result_label,
            image_height_em=image_height,
        )

        for col, tile in enumerate([self.original_tile, self.coef_tile, self.result_tile]):
            grid.addWidget(tile, 0, col)
            grid.setColumnStretch(col, 1)
        self.content.addLayout(grid)

        self.setFixedWidth(em(100))
        self.adjustSize()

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
            self.result_tile.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        utils = CapOvalityDefectUtils(self.collect_settings())
        draw = self.source_bgr.copy()
        is_oval = utils.check_ovality(None, self.source_bgr, draw, None, self.contour)

        self.original_tile.set_image(self.source_bgr)
        self.coef_tile.set_image(draw)
        self.result_tile.set_image(draw)
        set_status(self.result_label, DefectStatus.NG if is_oval else DefectStatus.OK)

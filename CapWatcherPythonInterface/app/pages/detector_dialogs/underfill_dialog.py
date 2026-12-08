from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtWidgets import QComboBox, QGridLayout, QStackedWidget

from ImageProcessing.ContourProcessor import (
    CAP_CONTRAST_OPTIONS,
    CAP_TYPE_OPTIONS,
    CapContrast,
    CapType,
    resolve_cap_type,
    split_cap_type,
)
from ImageProcessing.DefectProcessor import CapUnderfillDefectUtils, UnderfillDefectSettings

from ...theme import em
from ...widgets import WheelSafeComboBox, dspin, spin
from .common import BaseDefectDialog, DefectStatus, StageTile, set_status, status_label


class UnderfillDialog(BaseDefectDialog):
    def __init__(self, settings: UnderfillDefectSettings, **kwargs) -> None:
        self.caps_color = spin(settings.caps_color, 0, 255)
        self.green_threshold = spin(settings.green_threshold, 0, 255)
        self.cap_type_combo = WheelSafeComboBox()
        for cap_type in CAP_TYPE_OPTIONS:
            self.cap_type_combo.addItem(cap_type.label, cap_type)
        self.cap_contrast_combo = WheelSafeComboBox()
        for contrast in CAP_CONTRAST_OPTIONS:
            self.cap_contrast_combo.addItem(contrast.label, contrast)

        self.coef_radius = dspin(settings.coef_cap_radius_under_fill, 0.0, 1.0, 2, 0.01)
        self.inner_offset = spin(settings.inner_offset, 0, 999)
        self.rect_height = dspin(settings.rect_height_coef, 0.0, 1.0, 2, 0.01)
        self.rect_width = spin(settings.underfill_rect_width, 1, 9999)
        self.corrugations = spin(int(settings.corrugations_count_for_under_fill), 0, 999)

        super().__init__("Настройка параметров недолива", **kwargs)

        self._caps_stack = QStackedWidget()
        self._caps_stack.addWidget(self.caps_color)
        self._caps_stack.addWidget(self.green_threshold)

        for widget in [
            self.caps_color, self.green_threshold, self.coef_radius,
            self.inner_offset, self.rect_height, self.rect_width, self.corrugations,
        ]:
            widget.valueChanged.connect(lambda *_: self.run_pipeline())
        self.cap_type_combo.currentIndexChanged.connect(self._sync_cap_type)
        self.cap_contrast_combo.currentIndexChanged.connect(self._sync_cap_type)

        self._build()
        self.apply_settings(settings)
        self._sync_cap_type()
        self.run_pipeline()

    def _current_cap_type(self) -> CapType:
        value = self.cap_type_combo.currentData()
        return value if isinstance(value, CapType) else CapType.NOT_SELECTED

    def _current_contrast(self) -> CapContrast:
        value = self.cap_contrast_combo.currentData()
        return value if isinstance(value, CapContrast) else CapContrast.NOT_SPECIFIED

    def _resolved_cap_type(self) -> CapType:
        return resolve_cap_type(self._current_cap_type(), self._current_contrast())

    def _sync_cap_type(self, *_args) -> None:
        cap_type = self._current_cap_type()
        self.cap_contrast_combo.setEnabled(cap_type is CapType.COLORED)
        is_green = self._resolved_cap_type() is CapType.GREEN
        self._caps_stack.setCurrentIndex(1 if is_green else 0)
        self.run_pipeline()

    def _build(self) -> None:
        max_rows = 3
        image_height = 11.0
        columns = 4

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.2))
        grid.setVerticalSpacing(em(0.2))

        self.t_original = StageTile(
            "Оригинал", param_rows=max_rows, image_height_em=image_height
        )
        self.t_color = StageTile(
            "Цветокоррекция крышки",
            params=[
                ("Тип крышки:", self.cap_type_combo),
                ("Контрастность:", self.cap_contrast_combo),
                ("Цв. коррекция / Порог зелёного:", self._caps_stack),
            ],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_ellipse = StageTile(
            "Обрезка коронки",
            params=[("Часть радиуса для обрезки коронки:", self.coef_radius)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_mask = StageTile(
            "Маска кольца",
            params=[
                ("Внутренний отступ:", self.inner_offset),
                ("Коэффициент высоты коронки:", self.rect_height),
            ],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_stripe = StageTile(
            "Разворот коронки",
            params=[("Ширина вырезанной коронки:", self.rect_width)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_signal = StageTile(
            "Сигнал (FFT)",
            params=[("Количество зубцов на коронке:", self.corrugations)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.result_label = status_label()
        self.t_result = StageTile(
            "Итог",
            param_rows=max_rows,
            bottom_widget=self.result_label,
            image_height_em=image_height,
        )

        tiles = [
            self.t_original, self.t_color, self.t_ellipse, self.t_mask,
            self.t_stripe, self.t_signal, self.t_result,
        ]
        for index, tile in enumerate(tiles):
            row, col = divmod(index, columns)
            grid.addWidget(tile, row, col)
        for col in range(columns):
            grid.setColumnStretch(col, 1)
        self.content.addLayout(grid)

        # Ширина как в исходном окне; крупные изображения — за счёт двух рядов.
        self.setFixedWidth(em(88))
        self.adjustSize()

    def collect_settings(self) -> UnderfillDefectSettings:
        return UnderfillDefectSettings(
            caps_color=int(self.caps_color.value()),
            cap_type=self._resolved_cap_type(),
            green_threshold=int(self.green_threshold.value()),
            coef_cap_radius_under_fill=float(self.coef_radius.value()),
            rect_height_coef=float(self.rect_height.value()),
            inner_offset=int(self.inner_offset.value()),
            underfill_rect_width=int(self.rect_width.value()),
            corrugations_count_for_under_fill=float(self.corrugations.value()),
        )

    def apply_settings(self, settings: UnderfillDefectSettings) -> None:
        self.caps_color.setValue(settings.caps_color)
        self.green_threshold.setValue(settings.green_threshold)
        cap_type, contrast = split_cap_type(settings.cap_type)
        index = self.cap_type_combo.findData(cap_type)
        self.cap_type_combo.setCurrentIndex(index if index >= 0 else 0)
        index2 = self.cap_contrast_combo.findData(contrast)
        self.cap_contrast_combo.setCurrentIndex(index2 if index2 >= 0 else 0)
        self.coef_radius.setValue(settings.coef_cap_radius_under_fill)
        self.inner_offset.setValue(settings.inner_offset)
        self.rect_height.setValue(settings.rect_height_coef)
        self.rect_width.setValue(settings.underfill_rect_width)
        self.corrugations.setValue(int(settings.corrugations_count_for_under_fill))

    def run_pipeline(self) -> None:
        if self.source_bgr is None or self.contour is None or len(self.contour) < 5:
            self.t_original.set_image(self.source_bgr)
            for tile in [self.t_color, self.t_ellipse, self.t_mask, self.t_stripe, self.t_signal]:
                tile.set_image(None)
            self.t_result.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        utils = CapUnderfillDefectUtils(self.collect_settings())
        corrected = utils.create_corrected_image(self.source_bgr)
        corrected_gray = utils.create_gray(corrected)
        outer_ellipse, inner_ellipse = utils.create_ellipses(self.contour)
        ellipse_view = self.source_bgr.copy()
        cv2.ellipse(ellipse_view, outer_ellipse, (0, 255, 0), 2)
        cv2.ellipse(ellipse_view, inner_ellipse, (0, 0, 255), 2)
        crown_mask = utils.create_crown_mask(self.source_bgr, outer_ellipse, inner_ellipse)
        masked_gray = utils.apply_mask(corrected_gray, crown_mask)
        rect_height = utils.calculate_rect_height(outer_ellipse)
        stripe = utils.create_stripe(masked_gray, outer_ellipse, inner_ellipse, rect_height)
        signal = utils.build_signal(stripe, rect_height)
        signal_plot = self._create_signal_plot(signal)
        is_defect = utils.analyze_underfill_fft(signal)

        result_view = self.source_bgr.copy()
        utils.draw_result(result_view, inner_ellipse, is_defect)

        self.t_original.set_image(self.source_bgr)
        self.t_color.set_image(corrected)
        self.t_ellipse.set_image(ellipse_view)
        self.t_mask.set_image(masked_gray)
        self.t_stripe.set_image(stripe)
        self.t_signal.set_image(signal_plot)
        self.t_result.set_image(result_view)
        set_status(self.result_label, DefectStatus.NG if is_defect else DefectStatus.OK)

    @staticmethod
    def _create_signal_plot(signal: np.ndarray) -> np.ndarray:
        width = max(2, int(len(signal)))
        height = 300
        plot = np.zeros((height, width, 3), dtype=np.uint8)
        if signal is None or len(signal) < 2:
            return plot
        sig = np.asarray(signal, dtype=np.float32)
        s_min = float(sig.min())
        s_max = float(sig.max())
        s_range = s_max - s_min
        if s_range <= 1e-4:
            s_range = 1.0
        ys = height - 1 - ((sig - s_min) / s_range * (height - 1)).astype(np.int32)
        xs = np.arange(len(sig), dtype=np.int32)
        pts = np.stack([xs, ys], axis=1).reshape(-1, 1, 2)
        cv2.polylines(plot, [pts], False, (0, 255, 0), 1)
        return plot

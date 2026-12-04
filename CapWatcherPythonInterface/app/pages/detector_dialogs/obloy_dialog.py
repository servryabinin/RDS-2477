from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtWidgets import QGridLayout

from ImageProcessing.DefectProcessor import CapObloyDefectUtils, ObloyDefectSettings

from ...theme import em
from ...widgets import dspin, spin
from .common import (
    MORPH_SHAPES,
    MORPH_TYPES,
    BaseDefectDialog,
    DefectStatus,
    StageTile,
    combo_value,
    enum_combo,
    set_status,
    status_label,
)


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
        for widget in [
            self.offset, self.noise_area, self.morph_type,
            self.kernel, self.morph_shape, self.iterations, self.min_area,
        ]:
            handler = widget.valueChanged if hasattr(widget, "valueChanged") else widget.currentIndexChanged
            handler.connect(lambda *_: self.run_pipeline())
        self._build()
        self.run_pipeline()

    def _build(self) -> None:
        max_rows = 4
        image_height = 11.0
        columns = 4

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.2))
        grid.setVerticalSpacing(em(0.2))

        self.t_original = StageTile(
            "Оригинал", param_rows=max_rows, image_height_em=image_height
        )
        self.t_zone = StageTile(
            "Определение зоны анализа",
            params=[("Смещение от контура крышки:", self.offset)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_mask = StageTile(
            "Маска крышки", param_rows=max_rows, image_height_em=image_height
        )
        self.t_blur = StageTile(
            "Предполагаемый облой", param_rows=max_rows, image_height_em=image_height
        )
        self.t_filtered = StageTile(
            "Фильтрация шума в зоне поиска",
            params=[("Площадь шума:", self.noise_area)],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_morph = StageTile(
            "Морфология",
            params=[
                ("Тип морфологии:", self.morph_type),
                ("Размер ядра:", self.kernel),
                ("Тип структурирующего элемента:", self.morph_shape),
                ("Количество итераций:", self.iterations),
            ],
            param_rows=max_rows,
            image_height_em=image_height,
        )
        self.t_limits = StageTile(
            "Ограничения размеров облоя",
            params=[("Минимальный размер облоя:", self.min_area)],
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
            self.t_original, self.t_zone, self.t_mask, self.t_blur,
            self.t_filtered, self.t_morph, self.t_limits, self.t_result,
        ]
        for index, tile in enumerate(tiles):
            row, col = divmod(index, columns)
            grid.addWidget(tile, row, col)
        for col in range(columns):
            grid.setColumnStretch(col, 1)
        self.content.addLayout(grid)

        # Ширина как в исходном окне; крупные изображения — за счёт двух рядов.
        self.setFixedWidth(em(94))
        self.adjustSize()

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
        pass  # значения выставлены при создании контролов

    def run_pipeline(self) -> None:
        if (
            self.source_bgr is None
            or self.contour is None
            or len(self.contour) < 5
            or self.contour_result is None
        ):
            self.t_original.set_image(self.source_bgr)
            for tile in [self.t_zone, self.t_mask, self.t_blur, self.t_filtered, self.t_morph, self.t_limits]:
                tile.set_image(None)
            self.t_result.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        blur2 = self.contour_result.blur2
        if blur2 is None:
            self.t_original.set_image(self.source_bgr)
            self.t_result.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        utils = CapObloyDefectUtils(self.collect_settings())
        center = utils.compute_center(self.contour)
        radius = utils.compute_radius(self.contour, center)
        if radius <= 0:
            self.t_result.set_image(self.source_bgr)
            set_status(self.result_label, DefectStatus.NONE)
            return

        cap_mask = np.zeros(self.source_bgr.shape[:2], dtype=np.uint8)
        utils.create_cap_mask(cap_mask, self.source_bgr, center, radius)

        overlay = self.source_bgr.copy()
        blue = np.zeros_like(self.source_bgr)
        blue[:] = (255, 0, 0)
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
        self.t_result.set_image(contour_view)
        set_status(self.result_label, DefectStatus.NG if is_defect else DefectStatus.OK)

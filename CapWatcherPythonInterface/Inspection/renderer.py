"""Централизованная отрисовка разметки результата инспекции."""
from __future__ import annotations

import cv2
import numpy as np

from ImageProcessing.DefectProcessor import CapObloyDefectUtils
from ImageProcessing.DefectProcessor.cap_obloy_defect_utils import ObloyDefectSettings


class InspectionImageRenderer:
    """Наносит контур крышки и визуальные зоны анализа на кадр BGR."""

    @staticmethod
    def draw_contour(
        image: np.ndarray,
        contour: np.ndarray,
        color: tuple[int, int, int] = (0, 0, 255),
        thickness: int = 2,
    ) -> None:
        cv2.drawContours(image, [contour], -1, color, thickness)

    @staticmethod
    def draw_mask_overlay(
        image: np.ndarray,
        mask: np.ndarray,
        color: tuple[int, int, int],
        alpha: float = 0.35,
    ) -> None:
        if image.size == 0 or mask.size == 0:
            return
        if image.shape[:2] != mask.shape[:2]:
            mask = cv2.resize(
                mask,
                (image.shape[1], image.shape[0]),
                interpolation=cv2.INTER_NEAREST,
            )
        selected = mask > 0
        if not np.any(selected):
            return
        color_layer = np.empty_like(image)
        color_layer[:] = color
        blended = cv2.addWeighted(image, 1.0 - alpha, color_layer, alpha, 0)
        image[selected] = blended[selected]

    def draw_obloy_search_zone(
        self,
        image: np.ndarray,
        contour: np.ndarray,
        settings: ObloyDefectSettings,
    ) -> None:
        if contour is None or len(contour) < 5:
            return
        detector = CapObloyDefectUtils(settings)
        center = detector.compute_center(contour)
        radius = detector.compute_radius(contour, center)
        if radius <= 0:
            return
        mask = np.zeros(image.shape[:2], dtype=np.uint8)
        detector.create_cap_mask(mask, image, center, radius)
        self.draw_mask_overlay(image, mask, (255, 0, 0), alpha=0.35)

"""Детектор дефекта вкраплений."""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class InclusionDefectSettings:
    coef_cap_radius_inclusion: float = 0.95
    adaptive_type: int = cv2.ADAPTIVE_THRESH_MEAN_C
    threshold_type: int = cv2.THRESH_BINARY_INV
    block_size: int = 21
    c: float = 2.0
    morph_shape: int = cv2.MORPH_ELLIPSE
    morph_type: int = cv2.MORPH_OPEN
    kernel_size: int = 3
    morph_iterations: int = 1
    min_area_inclusion: float = 10.0
    max_area_inclusion: float = 1000.0
    inclusion_threshold: float = 0.5


class CapInclusionDefectUtils:
    def __init__(self, settings: InclusionDefectSettings) -> None:
        self._coef_cap_radius_inclusion = 0.95
        self._adaptive_type = cv2.ADAPTIVE_THRESH_MEAN_C
        self._threshold_type = cv2.THRESH_BINARY_INV
        self._block_size = 21
        self._c = 2.0
        self._morph_shape = cv2.MORPH_ELLIPSE
        self._morph_type = cv2.MORPH_OPEN
        self._kernel_size = 3
        self._morph_iterations = 1
        self._min_area_inclusion = 10.0
        self._max_area_inclusion = 1000.0
        self._inclusion_threshold = 0.5
        self.apply_settings(settings)

    def apply_settings(self, settings: InclusionDefectSettings) -> None:
        self.set_coef_cap_radius_inclusion(settings.coef_cap_radius_inclusion)
        self.set_adaptive_type(settings.adaptive_type)
        self.set_threshold_type(settings.threshold_type)
        self.set_block_size(settings.block_size)
        self.set_c(settings.c)
        self.set_morph_shape(settings.morph_shape)
        self.set_morph_type(settings.morph_type)
        self.set_kernel_size(settings.kernel_size)
        self.set_morph_iterations(settings.morph_iterations)
        self.set_min_area_inclusion(settings.min_area_inclusion)
        self.set_max_area_inclusion(settings.max_area_inclusion)
        self.set_inclusion_threshold(settings.inclusion_threshold)

    def set_coef_cap_radius_inclusion(self, value: float) -> None:
        self._coef_cap_radius_inclusion = value

    def set_adaptive_type(self, value: int) -> None:
        self._adaptive_type = value

    def set_threshold_type(self, value: int) -> None:
        self._threshold_type = value

    def set_block_size(self, value: int) -> None:
        self._block_size = value

    def set_c(self, value: float) -> None:
        self._c = value

    def set_morph_shape(self, value: int) -> None:
        self._morph_shape = value

    def set_morph_type(self, value: int) -> None:
        self._morph_type = value

    def set_kernel_size(self, value: int) -> None:
        self._kernel_size = value

    def set_morph_iterations(self, value: int) -> None:
        self._morph_iterations = value

    def set_min_area_inclusion(self, value: float) -> None:
        self._min_area_inclusion = value

    def set_max_area_inclusion(self, value: float) -> None:
        self._max_area_inclusion = value

    def set_inclusion_threshold(self, value: float) -> None:
        self._inclusion_threshold = value

    def get_settings(self) -> InclusionDefectSettings:
        return InclusionDefectSettings(
            coef_cap_radius_inclusion=self._coef_cap_radius_inclusion,
            adaptive_type=self._adaptive_type,
            threshold_type=self._threshold_type,
            block_size=self._block_size,
            c=self._c,
            morph_shape=self._morph_shape,
            morph_type=self._morph_type,
            kernel_size=self._kernel_size,
            morph_iterations=self._morph_iterations,
            min_area_inclusion=self._min_area_inclusion,
            max_area_inclusion=self._max_area_inclusion,
            inclusion_threshold=self._inclusion_threshold,
        )

    def check_for_inclusions(
        self,
        gray: np.ndarray,
        image: np.ndarray | None,
        draw_frame: np.ndarray,
        token=None,
        cap_contour: np.ndarray | None = None,
        raise_errors: bool = False,
    ) -> bool:
        try:
            self._check_cancelled(token)

            if cap_contour is None or len(cap_contour) < 5:
                logger.error(
                    "CheckForInclusions - проверка контура: "
                    "контур крышки пустой или содержит слишком мало точек"
                )
                return False

            self._check_cancelled(token)

            self.draw_search_area(draw_frame, cap_contour)
            step2 = self.adaptive_binarize_step(gray, cap_contour)
            step3 = self.morphology_step(step2)
            found = self.detect_inclusions_step(step3, draw_frame, token)
            return found
        except Exception as ex:
            if self._is_cancelled(ex):
                return False
            logger.exception("CheckForInclusions - error")
            if raise_errors:
                raise
            return False

    def draw_search_area(self, draw_frame: np.ndarray, cap_contour: np.ndarray) -> None:
        ellipse = cv2.fitEllipse(cap_contour)
        center = ellipse[0]
        radius = self._compute_radius(ellipse)
        cv2.circle(
            draw_frame,
            (int(center[0]), int(center[1])),
            int(radius),
            (255, 0, 0),
            2,
        )

    def adaptive_binarize_step(
        self, gray: np.ndarray, cap_contour: np.ndarray
    ) -> np.ndarray:
        ellipse = cv2.fitEllipse(cap_contour)
        mask = self._create_mask(gray.shape[:2], ellipse[0], self._compute_radius(ellipse))
        cropped = cv2.bitwise_and(gray, gray, mask=mask)
        binary = cv2.adaptiveThreshold(
            cropped,
            255,
            self._adaptive_type,
            self._threshold_type,
            self._block_size,
            self._c,
        )
        return binary

    def morphology_step(self, binary: np.ndarray) -> np.ndarray:
        kernel = cv2.getStructuringElement(
            self._morph_shape,
            (self._kernel_size, self._kernel_size),
        )
        result = cv2.morphologyEx(
            binary,
            self._morph_type,
            kernel,
            iterations=self._morph_iterations,
        )
        return result

    def _compute_radius(self, ellipse) -> float:
        (_cx, _cy), (width, height), _angle = ellipse
        return float(self._coef_cap_radius_inclusion * (width + height) / 4.0)

    @staticmethod
    def _create_mask(shape_hw, center, radius: float) -> np.ndarray:
        mask = np.zeros(shape_hw, dtype=np.uint8)
        cv2.circle(mask, (int(center[0]), int(center[1])), int(radius), 255, -1)
        return mask

    def detect_inclusions_step(
        self, filtered_binary: np.ndarray, draw_frame: np.ndarray, token=None
    ) -> bool:
        contours, _ = cv2.findContours(
            filtered_binary,
            cv2.RETR_LIST,
            cv2.CHAIN_APPROX_SIMPLE,
        )

        found = False
        for contour in contours:
            self._check_cancelled(token)
            area = cv2.contourArea(contour)
            if (
                area > self._min_area_inclusion
                and area < self._max_area_inclusion
                and self._is_circular_contour(contour)
            ):
                x, y, w, h = cv2.boundingRect(contour)
                cv2.rectangle(draw_frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
                found = True
        return found

    def _is_circular_contour(self, contour: np.ndarray) -> bool:
        perimeter = cv2.arcLength(contour, True)
        area = cv2.contourArea(contour)
        if perimeter <= 0:
            return False
        circularity = (4 * math.pi * area) / (perimeter * perimeter)
        return circularity > self._inclusion_threshold

    @staticmethod
    def _check_cancelled(token) -> None:
        if token is None:
            return
        if hasattr(token, "is_set") and token.is_set():
            raise InterruptedError("Operation cancelled")
        if hasattr(token, "throw_if_cancellation_requested"):
            token.throw_if_cancellation_requested()

    @staticmethod
    def _is_cancelled(ex: Exception) -> bool:
        return isinstance(ex, InterruptedError)


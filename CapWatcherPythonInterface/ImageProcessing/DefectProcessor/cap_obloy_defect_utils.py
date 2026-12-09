"""Детектор дефекта облоя."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class ObloyDefectSettings:
    cap_flash_offset: float = 5.0
    noise_contour_area: float = 10.0
    morph_shape: int = cv2.MORPH_ELLIPSE
    morph_type: int = cv2.MORPH_OPEN
    kernel_size: int = 3
    morph_iterations: int = 1
    min_area_obloy: float = 10.0


class CapObloyDefectUtils:
    def __init__(self, settings: ObloyDefectSettings) -> None:
        self._cap_flash_offset = 5.0
        self._noise_contour_area = 10.0
        self._morph_iterations = 1
        self._morph_shape = cv2.MORPH_ELLIPSE
        self._morph_type = cv2.MORPH_OPEN
        self._kernel_size = 3
        self._min_area_obloy = 10.0
        self._element_mask: np.ndarray | None = None

        self.set_cap_flash_offset(settings.cap_flash_offset)
        self.set_noise_contour_area(settings.noise_contour_area)
        self.set_kernel_size(settings.kernel_size)
        self.set_morph_shape(settings.morph_shape)
        self.set_morph_type(settings.morph_type)
        self.set_morph_iterations(settings.morph_iterations)
        self.set_min_area_obloy(settings.min_area_obloy)
        self.init_kernel()

    def set_cap_flash_offset(self, value: float) -> None:
        self._cap_flash_offset = value

    def set_noise_contour_area(self, value: float) -> None:
        self._noise_contour_area = value

    def set_morph_shape(self, value: int) -> None:
        self._morph_shape = value
        self.init_kernel()

    def set_morph_type(self, value: int) -> None:
        self._morph_type = value

    def set_kernel_size(self, value: int) -> None:
        self._kernel_size = value
        self.init_kernel()

    def set_morph_iterations(self, value: int) -> None:
        self._morph_iterations = value

    def set_min_area_obloy(self, value: float) -> None:
        self._min_area_obloy = value

    def get_settings(self) -> ObloyDefectSettings:
        return ObloyDefectSettings(
            cap_flash_offset=self._cap_flash_offset,
            noise_contour_area=self._noise_contour_area,
            morph_shape=self._morph_shape,
            morph_type=self._morph_type,
            kernel_size=self._kernel_size,
            morph_iterations=self._morph_iterations,
            min_area_obloy=self._min_area_obloy,
        )

    def check_for_obloy_defects(
        self,
        gray: np.ndarray | None,
        image: np.ndarray,
        draw_frame: np.ndarray,
        token=None,
        cap_contour: np.ndarray | None = None,
        blur_channel1: np.ndarray | None = None,
        blur_channel2: np.ndarray | None = None,
        cap_radius_mask: np.ndarray | None = None,
        raise_errors: bool = False,
    ) -> bool:
        try:
            self._check_cancelled(token)

            if cap_contour is None or len(cap_contour) < 5:
                return False
            if blur_channel1 is None or blur_channel2 is None:
                return False

            center = self.compute_center(cap_contour)
            radius = self.compute_radius(cap_contour, center)
            if radius <= 0:
                return False

            if cap_radius_mask is None:
                cap_radius_mask = np.zeros(image.shape[:2], dtype=np.uint8)

            self.create_cap_mask(cap_radius_mask, image, center, radius)
            and_result = self.apply_cap_mask(cap_radius_mask, blur_channel2)
            filtered_blur = self.filter_noise(and_result)
            morph_input = self.apply_morphology(filtered_blur)
            valid_contours = self.analyze(morph_input)

            is_defect = self.is_obloy_exist(valid_contours)
            self.draw_if_needed(is_defect, draw_frame, valid_contours)
            return is_defect
        except Exception as ex:
            if self._is_cancelled(ex):
                return False
            logger.exception("CheckForObloyDefects")
            if raise_errors:
                raise
            return False

    def apply_cap_mask(self, cap_radius_mask: np.ndarray, blur2: np.ndarray) -> np.ndarray:
        resized_mask = cap_radius_mask
        if cap_radius_mask.shape[:2] != blur2.shape[:2]:
            resized_mask = cv2.resize(
                cap_radius_mask,
                (blur2.shape[1], blur2.shape[0]),
                interpolation=cv2.INTER_NEAREST,
            )

        if resized_mask.dtype != blur2.dtype:
            resized_mask = resized_mask.astype(blur2.dtype)

        return cv2.bitwise_and(resized_mask, blur2)

    def apply_morphology(self, and_result: np.ndarray) -> np.ndarray:
        if self._element_mask is None:
            self.init_kernel()
        return cv2.morphologyEx(and_result, self._morph_type, self._element_mask)

    def analyze(self, input_mat: np.ndarray) -> list[np.ndarray]:
        contours, _ = cv2.findContours(
            input_mat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        valid_contours: list[np.ndarray] = []
        for c in contours:
            area = cv2.contourArea(c)
            if area >= self._min_area_obloy:
                valid_contours.append(c)
        return valid_contours

    def is_obloy_exist(self, valid_contours: list[np.ndarray]) -> bool:
        return len(valid_contours) > 0

    def draw_if_needed(
        self, is_defect: bool, draw_frame: np.ndarray, valid_contours: list[np.ndarray]
    ) -> None:
        if not is_defect:
            return
        cv2.drawContours(draw_frame, valid_contours, -1, (0, 0, 255), 2)

    @staticmethod
    def compute_center(contour: np.ndarray) -> tuple[int, int]:
        m = cv2.moments(contour)
        if abs(m["m00"]) < 1e-6:
            return (0, 0)
        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        if np.isnan(cx) or np.isnan(cy) or np.isinf(cx) or np.isinf(cy):
            return (0, 0)
        return (int(cx), int(cy))

    @staticmethod
    def compute_radius(cap_contour: np.ndarray, center: tuple[int, int]) -> float:
        pts = cap_contour.reshape(-1, 2).astype(np.float64)
        dx = pts[:, 0] - center[0]
        dy = pts[:, 1] - center[1]
        return float(np.sqrt(dx * dx + dy * dy).mean()) if len(pts) else 0.0

    def create_cap_mask(
        self,
        cap_radius_mask: np.ndarray,
        image: np.ndarray | None,
        center: tuple[int, int],
        radius: float,
    ) -> None:
        if cap_radius_mask is None or cap_radius_mask.size == 0:
            return
        if radius <= 0 or np.isnan(radius) or np.isinf(radius):
            return
        self.get_ideal_cap_mask(
            cap_radius_mask,
            center,
            float(radius + 3.0),
            float(radius + 3.0 + self._cap_flash_offset),
        )

    def filter_noise(self, blur2: np.ndarray) -> np.ndarray:
        filtered = np.zeros(blur2.shape[:2], dtype=np.uint8)
        contours, _ = cv2.findContours(
            blur2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        for contour in contours:
            if cv2.contourArea(contour) < self._noise_contour_area:
                continue
            cv2.drawContours(filtered, [contour], -1, 255, -1)
        return filtered

    @staticmethod
    def get_ideal_cap_mask(
        mask: np.ndarray,
        center: tuple[int, int],
        inner_radius: float,
        outer_radius: float,
    ) -> None:
        if mask is None or mask.size == 0:
            return
        inner_radius = max(0.0, inner_radius)
        outer_radius = max(0.0, outer_radius)
        if outer_radius <= inner_radius:
            return
        mask[:] = 0
        outer = np.zeros(mask.shape[:2], dtype=np.uint8)
        inner = np.zeros(mask.shape[:2], dtype=np.uint8)
        cv2.circle(outer, center, int(outer_radius), 255, -1)
        cv2.circle(inner, center, int(inner_radius), 255, -1)
        cv2.subtract(outer, inner, dst=mask)

    def init_kernel(self) -> None:
        size = max(1, int(self._kernel_size))
        self._element_mask = cv2.getStructuringElement(
            self._morph_shape,
            (size, size),
            (size // 2, size // 2),
        )

    def dispose(self) -> None:
        self._element_mask = None

    def close(self) -> None:
        self.dispose()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.dispose()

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

"""Детектор дефекта непрокраса."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class PaintDefectSettings:
    min_area_inpaint_defect: float = 10.0
    min_inpaint_white_threshold: float = 200.0
    s_min: float = 0.0
    s_max: float = 0.5
    v_min: float = 0.3
    v_max: float = 1.0


class CapPaintDefectUtils:
    def __init__(self, settings: PaintDefectSettings) -> None:
        self._min_area_inpaint_defect = 10.0
        self._min_inpaint_white_threshold = 200.0
        self._s_min = 0.0
        self._s_max = 0.5
        self._v_min = 0.3
        self._v_max = 1.0
        self.apply_settings(settings)

    def apply_settings(self, settings: PaintDefectSettings) -> None:
        self.set_min_area_inpaint_defect(settings.min_area_inpaint_defect)
        self.set_min_inpaint_white_threshold(settings.min_inpaint_white_threshold)
        self.set_s_min(settings.s_min)
        self.set_s_max(settings.s_max)
        self.set_v_min(settings.v_min)
        self.set_v_max(settings.v_max)

    def set_min_area_inpaint_defect(self, value: float) -> None:
        self._min_area_inpaint_defect = value

    def set_min_inpaint_white_threshold(self, value: float) -> None:
        self._min_inpaint_white_threshold = value

    def set_s_min(self, value: float) -> None:
        self._s_min = value

    def set_s_max(self, value: float) -> None:
        self._s_max = value

    def set_v_min(self, value: float) -> None:
        self._v_min = value

    def set_v_max(self, value: float) -> None:
        self._v_max = value

    def get_settings(self) -> PaintDefectSettings:
        return PaintDefectSettings(
            min_area_inpaint_defect=self._min_area_inpaint_defect,
            min_inpaint_white_threshold=self._min_inpaint_white_threshold,
            s_min=self._s_min,
            s_max=self._s_max,
            v_min=self._v_min,
            v_max=self._v_max,
        )

    def check_for_paint_defects(
        self,
        gray: np.ndarray | None,
        image: np.ndarray,
        draw_frame: np.ndarray,
        token=None,
        cap_contour: np.ndarray | None = None,
        raise_errors: bool = False,
    ) -> bool:
        try:
            if cap_contour is None or len(cap_contour) < 5:
                logger.error(
                    "CheckForPaintDefects - проверка контура: "
                    "контур крышки пустой или содержит слишком мало точек"
                )
                return False

            white_mask = self.create_white_mask_step(image, cap_contour)
            masked_defects = self.create_masked_defects_step(
                white_mask, image, cap_contour
            )
            return self.draw_paint_defect_contours_step(
                masked_defects, image, draw_frame, token
            )
        except Exception:
            logger.exception("CheckForPaintDefects")
            if raise_errors:
                raise
            return False

    def create_white_mask_step(
        self, image: np.ndarray, cap_contour: np.ndarray
    ) -> np.ndarray:
        hsv = self._create_hsv(image)
        cap_mask = self._create_cap_mask(image, cap_contour)
        masked_hsv = self._apply_mask_to_hsv(hsv, cap_mask)
        return self._create_white_mask(masked_hsv)

    def create_masked_defects_step(
        self, white_mask: np.ndarray, image: np.ndarray, cap_contour: np.ndarray
    ) -> np.ndarray:
        cap_mask = self._create_cap_mask(image, cap_contour)
        defects_mask = self._create_defects_mask(white_mask)
        return self._apply_defects_mask(defects_mask, cap_mask)

    def draw_paint_defect_contours_step(
        self,
        masked_defects: np.ndarray,
        image: np.ndarray,
        draw_frame: np.ndarray,
        token=None,
    ) -> bool:
        contours = self._find_contours(masked_defects, token)
        significant_contours = [
            c for c in contours if cv2.contourArea(c) > self._min_area_inpaint_defect
        ]
        defects = self._process_contours(significant_contours, image, token)
        self._draw_defects(draw_frame, defects)
        return len(defects) > 0

    @staticmethod
    def _create_hsv(image: np.ndarray) -> np.ndarray:
        try:
            return cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        except Exception:
            logger.exception("CreateHsv - ошибка HSV")
            raise

    @staticmethod
    def _create_cap_mask(image: np.ndarray, cap_contour: np.ndarray) -> np.ndarray:
        try:
            mask = np.zeros(image.shape[:2], dtype=np.uint8)
            cv2.fillPoly(mask, [cap_contour], 255)
            return mask
        except Exception:
            logger.exception("CreateCapMask - ошибка маски")
            raise

    @staticmethod
    def _apply_mask_to_hsv(hsv: np.ndarray, cap_mask: np.ndarray) -> np.ndarray:
        return cv2.bitwise_and(hsv, hsv, mask=cap_mask)

    def _create_white_mask(self, hsv: np.ndarray) -> np.ndarray:
        try:
            lower = np.array([0, 255 * self._s_min, 255 * self._v_min], dtype=np.uint8)
            upper = np.array(
                [180, 255 * self._s_max, 255 * self._v_max], dtype=np.uint8
            )
            return cv2.inRange(hsv, lower, upper)
        except Exception:
            logger.exception("CreateWhiteMask - ошибка InRange")
            raise

    @staticmethod
    def _create_defects_mask(white_mask: np.ndarray) -> np.ndarray:
        return cv2.bitwise_not(white_mask)

    @staticmethod
    def _apply_defects_mask(defects_mask: np.ndarray, cap_mask: np.ndarray) -> np.ndarray:
        return cv2.bitwise_and(defects_mask, cap_mask)

    @staticmethod
    def _find_contours(masked_defects: np.ndarray, token=None):
        contours, _ = cv2.findContours(
            masked_defects, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        CapPaintDefectUtils._check_cancelled(token)
        return contours

    def _process_contours(
        self, contours: list[np.ndarray], image: np.ndarray, token=None
    ) -> list[np.ndarray]:
        result: list[np.ndarray] = []
        for contour in contours:
            self._check_cancelled(token)
            try:
                contour_mask = np.zeros(image.shape[:2], dtype=np.uint8)
                cv2.fillPoly(contour_mask, [contour], 255)
                mean_color = cv2.mean(image, mask=contour_mask)
                # Val2 в OpenCvSharp Scalar соответствует каналу R (BGR: B=0,G=1,R=2)
                if abs(mean_color[2] - 255) < self._min_inpaint_white_threshold:
                    result.append(contour)
            except Exception:
                logger.exception("ProcessContours - ошибка обработки контура")
        return result

    @staticmethod
    def _draw_defects(draw_frame: np.ndarray, defects: list[np.ndarray]) -> None:
        if not defects:
            return
        try:
            cv2.drawContours(draw_frame, defects, -1, (0, 0, 255), 2)
            for contour in defects:
                x, y, w, h = cv2.boundingRect(contour)
                cv2.rectangle(draw_frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
        except Exception:
            logger.exception("DrawDefects - ошибка отрисовки")

    @staticmethod
    def _check_cancelled(token) -> None:
        if token is None:
            return
        if hasattr(token, "is_set") and token.is_set():
            raise InterruptedError("Operation cancelled")
        if hasattr(token, "throw_if_cancellation_requested"):
            token.throw_if_cancellation_requested()

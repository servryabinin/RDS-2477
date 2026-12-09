"""Детектор дефекта овальности крышки."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class OvalityDefectSettings:
    ovality_threshold: float = 0.96


class CapOvalityDefectUtils:
    def __init__(self, settings: OvalityDefectSettings) -> None:
        self._ovality_threshold = 0.0
        self.set_threshold(settings.ovality_threshold)

    def set_threshold(self, value: float) -> None:
        self._ovality_threshold = value

    def get_settings(self) -> OvalityDefectSettings:
        return OvalityDefectSettings(ovality_threshold=self._ovality_threshold)

    def check_ovality(
        self,
        gray: np.ndarray | None,
        image: np.ndarray | None,
        draw_frame: np.ndarray,
        token=None,
        cap_contour: np.ndarray | None = None,
        raise_errors: bool = False,
    ) -> bool:
        try:
            self._check_cancelled(token)

            if not self._is_contour_valid(cap_contour):
                self._log_invalid_contour()
                return False

            self._check_cancelled(token)

            ellipse = self._fit_cap_ellipse(cap_contour)
            axis_ratio = self._calculate_axis_ratio(ellipse)
            is_oval = self._is_oval(axis_ratio)
            self._try_draw_result(draw_frame, ellipse, axis_ratio, is_oval)
            return is_oval
        except Exception as ex:
            if self._is_cancelled(ex):
                return False
            logger.exception("CheckOvality - ошибка при расчёте овальности крышки")
            if raise_errors:
                raise
            return False

    @staticmethod
    def _is_contour_valid(contour: np.ndarray | None) -> bool:
        return contour is not None and len(contour) >= 5

    @staticmethod
    def _log_invalid_contour() -> None:
        logger.error(
            "CheckOvality - проверка наличия контуров: "
            "контур для проверки овальности пустой или содержит недостаточно точек"
        )

    @staticmethod
    def _fit_cap_ellipse(contour: np.ndarray):
        return cv2.fitEllipse(contour)

    @staticmethod
    def _calculate_axis_ratio(ellipse) -> float:
        (_cx, _cy), (width, height), _angle = ellipse
        major_axis = max(width, height)
        minor_axis = min(width, height)
        if major_axis <= 0:
            return 0.0
        return float(minor_axis / major_axis)

    def _is_oval(self, axis_ratio: float) -> bool:
        return axis_ratio < self._ovality_threshold

    @staticmethod
    def _try_draw_result(
        draw_frame: np.ndarray,
        ellipse,
        axis_ratio: float,
        is_oval: bool,
    ) -> None:
        try:
            color = (0, 0, 255) if is_oval else (0, 255, 0)
            cv2.ellipse(draw_frame, ellipse, color, 2)
            cv2.putText(
                draw_frame,
                f"Ratio: {axis_ratio:.5f}",
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                color,
                2,
            )
        except Exception:
            logger.exception("CheckOvality - ошибка при рисовании эллипса или текста")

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

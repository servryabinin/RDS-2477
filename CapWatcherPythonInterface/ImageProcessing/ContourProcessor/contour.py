"""Алгоритм поиска контура крышки (порт C# CapContourUtils).

Модуль не зависит от Qt: на входе — изображение OpenCV в BGR и параметры
рецепта, на выходе — контур и промежуточные изображения этапов.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .enums import COLOR_CAP_TYPES, CapType


@dataclass
class CapRecipeParams:
    """Параметры рецепта, соответствующие элементам страницы «Рецепты»."""

    caps_color: int = 128
    window: int = 5
    morph_size: int = 1
    saturation_color: int = 128
    contour_correction_color: float = 1.15
    cap_type: CapType = CapType.WHITE
    green_threshold: int = 40

    saturation_black_or_brown: int = 128
    median_filter: int = 3
    canny_threshold: int = 100
    contour_correction_black_or_brown: float = 1.15


@dataclass
class CapContourResult:
    """Результат поиска контура и изображения всех этапов обработки."""

    contour: np.ndarray | None
    blur1: np.ndarray | None = None
    blur2: np.ndarray | None = None
    mask: np.ndarray | None = None
    stages: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def has_contour(self) -> bool:
        return self.contour is not None and len(self.contour) >= 5


class CapContourUtils:
    """Реализация поиска контура для цветных и чёрных/коричневых крышек."""

    def __init__(self, params: CapRecipeParams | None = None) -> None:
        self.params = params or CapRecipeParams()
        self._element1: np.ndarray | None = None
        self._element2: np.ndarray | None = None
        self._rebuild_morphology()

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def set_params(self, params: CapRecipeParams) -> None:
        rebuild = params.morph_size != self.params.morph_size
        self.params = params
        if rebuild:
            self._rebuild_morphology()

    def _rebuild_morphology(self) -> None:
        size = 2 * max(1, self.params.morph_size) + 1
        self._element1 = cv2.getStructuringElement(cv2.MORPH_RECT, (size, size))
        self._element2 = cv2.getStructuringElement(cv2.MORPH_CROSS, (size, size))

    # ------------------------------------------------------------------
    # Общий вход
    # ------------------------------------------------------------------
    def get_cap_contour(
        self,
        image: np.ndarray,
        gray: np.ndarray | None = None,
    ) -> CapContourResult | None:
        if image is None or image.size == 0:
            return None
        if self.params.cap_type is CapType.NOT_SELECTED:
            return None
        if self.params.cap_type is CapType.BLACK_OR_BROWN:
            return self._get_black_or_brown_contour(image)
        return self._get_color_cap_contour(image)

    # ------------------------------------------------------------------
    # Цветные крышки
    # ------------------------------------------------------------------
    def _get_color_cap_contour(self, image: np.ndarray) -> CapContourResult:
        params = self.params
        sat = self.apply_saturation_step(image, params.saturation_color)
        caps = self.apply_caps_color_step(
            sat,
            params.caps_color,
            params.cap_type,
            params.green_threshold,
        )
        channels = self.apply_window_step(caps, params.window)
        # Морфология меняет channels[1] на месте, поэтому для превью
        # оконного фильтра сохраняем канал до этой операции.
        window_img = channels[1].copy()
        self.apply_morphology_step(channels, self._element1, self._element2)
        contour = self.get_max_contour(channels[2])
        contour = self.correct_contour(contour, params.contour_correction_color)
        result_img = self.draw_contour(image, contour)

        return CapContourResult(
            contour=contour,
            blur1=channels[1],
            blur2=channels[2],
            mask=caps,
            stages={
                "saturation": sat,
                "caps_color": caps,
                "window": window_img,
                "morphology": channels[2],
                "contour": result_img,
            },
        )

    def apply_caps_color_step(
        self,
        input_img: np.ndarray,
        caps_color: int,
        cap_type: CapType,
        green_threshold: int,
    ) -> np.ndarray:
        result = input_img.copy()
        if result.ndim != 3 or result.shape[2] != 3:
            raise ValueError("Ожидается 3-канальное 8-битное изображение.")
        self.nonlinear_background_decolorization(
            result,
            caps_color,
            cap_type,
            green_threshold,
        )
        return result

    def apply_window_step(self, input_img: np.ndarray, window: int) -> list[np.ndarray]:
        channels = list(cv2.split(input_img))
        size = max(1, int(window))
        if size % 2 == 0:
            size += 1
        channels[1] = cv2.GaussianBlur(channels[0], (size, size), 4)
        return channels

    def apply_morphology_step(
        self,
        channels: list[np.ndarray],
        element1: np.ndarray,
        element2: np.ndarray,
    ) -> None:
        _, channels[0] = cv2.threshold(
            channels[1], 128, 255, cv2.THRESH_OTSU | cv2.THRESH_BINARY
        )
        channels[1] = cv2.morphologyEx(channels[0], cv2.MORPH_DILATE, element1)
        channels[2] = cv2.morphologyEx(channels[1], cv2.MORPH_ERODE, element2)
        channels[2] = cv2.medianBlur(channels[2], 5)

    @staticmethod
    def get_max_contour(image: np.ndarray) -> np.ndarray | None:
        contours, _ = cv2.findContours(
            image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        if not contours:
            return None
        return max(contours, key=cv2.contourArea)

    @staticmethod
    def nonlinear_background_decolorization(
        img: np.ndarray,
        n_white: int,
        cap_type: CapType,
        green_threshold: int,
    ) -> None:
        divisor = max(1, int(n_white))
        threshold = max(0, min(255, int(green_threshold)))
        if cap_type is not CapType.GREEN:
            scaled = (img.astype(np.uint16) * 255) // divisor
            img[:] = np.clip(scaled, 0, 255).astype(np.uint8)
        else:
            blue = img[:, :, 0].astype(np.int16)
            red = img[:, :, 2].astype(np.int16)
            green = img[:, :, 1].astype(np.int16)
            img[:, :, 1] = np.abs(
                green - ((blue + red) >> 1)
            ).clip(0, 255).astype(np.uint8)

        if cap_type not in COLOR_CAP_TYPES:
            return

        blue = img[:, :, 0].astype(np.int16)
        green = img[:, :, 1].astype(np.int16)
        red = img[:, :, 2].astype(np.int16)

        if cap_type is CapType.GREEN:
            img[:, :, 0] = np.where(
                green < threshold, 0, 255
            ).astype(np.uint8)
        elif cap_type is CapType.YELLOW:
            img[:, :, 0] = ((3 * red + green) >> 2).clip(0, 255).astype(np.uint8)
        else:
            img[:, :, 0] = np.abs(
                blue - ((green + red) >> 1)
            ).clip(0, 255).astype(np.uint8)

    # ------------------------------------------------------------------
    # Чёрные/коричневые крышки
    # ------------------------------------------------------------------
    def _get_black_or_brown_contour(self, image: np.ndarray) -> CapContourResult:
        params = self.params
        sat = self.apply_saturation_step(image, params.saturation_black_or_brown)
        gray = self.apply_gray_step(sat)
        blurred = self.apply_median_step(gray, params.median_filter)
        edges = self.apply_canny_step(blurred, params.canny_threshold)
        contour = self.apply_ellipse_step(edges)
        contour = self.correct_contour(contour, params.contour_correction_black_or_brown)
        result_img = self.draw_contour(image, contour)

        return CapContourResult(
            contour=contour,
            blur1=blurred,
            blur2=edges,
            mask=np.zeros(edges.shape[:2], dtype=np.uint8),
            stages={
                "saturation": sat,
                "gray": gray,
                "median": blurred,
                "edges": edges,
                "contour": result_img,
            },
        )

    @staticmethod
    def apply_gray_step(input_img: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(input_img, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def apply_median_step(input_img: np.ndarray, median_filter: int) -> np.ndarray:
        size = max(1, int(median_filter))
        if size % 2 == 0:
            size += 1
        return cv2.medianBlur(input_img, size)

    @staticmethod
    def apply_canny_step(input_img: np.ndarray, canny_threshold: int) -> np.ndarray:
        return cv2.Canny(input_img, max(0, int(canny_threshold)), 255)

    @staticmethod
    def apply_ellipse_step(image: np.ndarray) -> np.ndarray | None:
        contours, _ = cv2.findContours(
            image, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE
        )
        all_points = [point for contour in contours for point in contour]
        if len(all_points) < 5:
            return None

        hull = cv2.convexHull(np.array(all_points, dtype=np.int32))
        if len(hull) < 5:
            return hull.reshape(-1, 1, 2)

        ellipse = cv2.fitEllipse(hull)
        (cx, cy), (width, height), angle = ellipse
        points = cv2.ellipse2Poly(
            (int(cx), int(cy)),
            (max(1, int(width / 2)), max(1, int(height / 2))),
            int(angle),
            0,
            360,
            1,
        )
        return np.array(points, dtype=np.int32).reshape(-1, 1, 2)

    # ------------------------------------------------------------------
    # Общие методы
    # ------------------------------------------------------------------
    @staticmethod
    def apply_saturation_step(input_img: np.ndarray, saturation: int) -> np.ndarray:
        return CapContourUtils.simulate_camera_saturation(input_img, saturation)

    @staticmethod
    def simulate_camera_saturation(img: np.ndarray, saturation: int) -> np.ndarray:
        if img is None or img.size == 0:
            raise ValueError("Пустое изображение.")
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hsv[:, :, 1] = np.clip(
            hsv[:, :, 1].astype(np.float32) * (int(saturation) / 128.0), 0, 255
        ).astype(np.uint8)
        return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

    @staticmethod
    def correct_contour(
        contour: np.ndarray | None, threshold: float
    ) -> np.ndarray | None:
        if contour is None or len(contour) < 5:
            return contour

        ellipse = cv2.fitEllipse(contour)
        (cx, cy), (width, height), _ = ellipse
        a = max(1.0, float(width) / 2.0)
        b = max(1.0, float(height) / 2.0)

        points = contour.reshape(-1, 2).astype(np.float32)
        dx = points[:, 0] - cx
        dy = points[:, 1] - cy
        norm = (dx * dx) / (a * a) + (dy * dy) / (b * b)

        mask = norm > threshold
        if not np.any(mask):
            return contour

        scale = 1.0 / np.sqrt(norm[mask])
        fixed = points.copy()
        fixed[mask, 0] = cx + dx[mask] * scale
        fixed[mask, 1] = cy + dy[mask] * scale
        return np.rint(fixed).astype(np.int32).reshape(-1, 1, 2)

    @staticmethod
    def draw_contour(
        image: np.ndarray,
        contour: np.ndarray | None,
        color: tuple[int, int, int] = (0, 0, 255),
        thickness: int = 2,
    ) -> np.ndarray:
        result = image.copy()
        if contour is not None and len(contour) >= 5:
            cv2.polylines(result, [contour], True, color, thickness)
        return result

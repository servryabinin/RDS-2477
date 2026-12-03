"""Детектор дефекта недолива."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class UnderfillDefectSettings:
    caps_color: int = 128
    decolorize_background: bool = False
    normalize_brightness: bool = False
    preserve_details: bool = False
    coef_cap_radius_under_fill: float = 0.8
    rect_height_coef: float = 0.5
    inner_offset: int = 5
    underfill_rect_width: int = 100
    corrugations_count_for_under_fill: float = 48.0


class CapUnderfillDefectUtils:
    def __init__(self, settings: UnderfillDefectSettings) -> None:
        self._caps_color: int = 128
        self._decolorize_background: bool = False
        self._normalize_brightness: bool = False
        self._preserve_details: bool = False

        self._coef_cap_radius_under_fill: float = 0.8
        self._rect_height_coef: float = 0.5
        self._inner_offset: int = 5
        self._underfill_rect_width: int = 100
        self._corrugations_count_for_under_fill: float = 48.0

        self._sin_table: np.ndarray | None = None
        self._cos_table: np.ndarray | None = None

        self.set_caps_color(settings.caps_color)
        self.set_decolorize_background(settings.decolorize_background)
        self.set_normalize_brightness(settings.normalize_brightness)
        self.set_preserve_details(settings.preserve_details)
        self.set_coef_cap_radius_under_fill(settings.coef_cap_radius_under_fill)
        self.set_rect_height_coef(settings.rect_height_coef)
        self.set_inner_offset(settings.inner_offset)
        self.set_underfill_rect_width(settings.underfill_rect_width)
        self.set_corrugations_count_for_under_fill(
            settings.corrugations_count_for_under_fill
        )

    def set_caps_color(self, value: int) -> None:
        self._caps_color = int(value)

    def set_decolorize_background(self, value: bool) -> None:
        self._decolorize_background = bool(value)

    def set_normalize_brightness(self, value: bool) -> None:
        self._normalize_brightness = bool(value)

    def set_preserve_details(self, value: bool) -> None:
        self._preserve_details = bool(value)

    def set_coef_cap_radius_under_fill(self, value: float) -> None:
        self._coef_cap_radius_under_fill = float(value)

    def set_rect_height_coef(self, value: float) -> None:
        self._rect_height_coef = float(value)

    def set_inner_offset(self, value: int) -> None:
        self._inner_offset = int(value)

    def set_underfill_rect_width(self, value: int) -> None:
        self._underfill_rect_width = int(value)
        self.initialize_trig_tables()

    def set_corrugations_count_for_under_fill(self, value: float) -> None:
        self._corrugations_count_for_under_fill = float(value)

    def get_settings(self) -> UnderfillDefectSettings:
        return UnderfillDefectSettings(
            caps_color=self._caps_color,
            decolorize_background=self._decolorize_background,
            normalize_brightness=self._normalize_brightness,
            preserve_details=self._preserve_details,
            coef_cap_radius_under_fill=self._coef_cap_radius_under_fill,
            rect_height_coef=self._rect_height_coef,
            inner_offset=self._inner_offset,
            underfill_rect_width=self._underfill_rect_width,
            corrugations_count_for_under_fill=self._corrugations_count_for_under_fill,
        )

    def initialize_trig_tables(self) -> None:
        width = max(1, int(self._underfill_rect_width))
        theta = (2.0 * np.pi / width) * np.arange(width, dtype=np.float64)
        self._sin_table = np.sin(theta)
        self._cos_table = np.cos(theta)

    def check_for_under_fill_defects(
        self,
        gray: np.ndarray | None,
        image: np.ndarray,
        draw_frame: np.ndarray,
        token=None,
        cap_contour: np.ndarray | None = None,
    ) -> bool:
        try:
            self._check_cancelled(token)

            if cap_contour is None or len(cap_contour) < 5:
                logger.error(
                    "CheckForUnderFillDefects - проверка наличия контура: "
                    "контур для проверки недолива пустой или содержит недостаточно точек"
                )
                return False

            corrected_color = self.create_corrected_image(image)
            corrected_gray = self.create_gray(corrected_color)

            self._check_cancelled(token)

            outer_ellipse, inner_ellipse = self.create_ellipses(cap_contour)
            rect_height = self.calculate_rect_height(outer_ellipse)

            crown_mask = self.create_crown_mask(image, outer_ellipse, inner_ellipse)
            masked_gray = self.apply_mask(corrected_gray, crown_mask)
            stripe = self.create_stripe(
                masked_gray, outer_ellipse, inner_ellipse, rect_height
            )

            self._check_cancelled(token)

            signal = self.build_signal(stripe, rect_height)
            has_underfill = self.analyze_underfill_fft(signal)
            self.draw_result(draw_frame, inner_ellipse, has_underfill)
            return has_underfill
        except Exception as ex:
            if self._is_cancelled(ex):
                return False
            logger.exception("CheckForUnderFillDefects - ошибка при определении недолива")
            return False

    def create_corrected_image(self, image: np.ndarray) -> np.ndarray:
        try:
            result = image.copy()
            self.nonlinear_background_decolorization(
                result,
                self._caps_color,
                self._decolorize_background,
                self._normalize_brightness,
                self._preserve_details,
            )
            return result
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка коррекции цвета")
            raise

    @staticmethod
    def create_gray(image: np.ndarray) -> np.ndarray:
        try:
            return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка создания grayscale")
            raise

    def create_ellipses(self, contour: np.ndarray):
        try:
            outer_ellipse = cv2.fitEllipse(contour)
            (cx, cy), (w, h), angle = outer_ellipse
            inner_size = (
                float(w * self._coef_cap_radius_under_fill),
                float(h * self._coef_cap_radius_under_fill),
            )
            inner_ellipse = ((cx, cy), inner_size, angle)
            return outer_ellipse, inner_ellipse
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка построения эллипсов")
            raise

    def calculate_rect_height(self, ellipse) -> int:
        (_cx, _cy), (w, h), _angle = ellipse
        return int(max(w, h) * self._rect_height_coef)

    @staticmethod
    def create_crown_mask(
        image: np.ndarray, outer_ellipse, inner_ellipse
    ) -> np.ndarray:
        try:
            mask = np.zeros(image.shape[:2], dtype=np.uint8)
            cv2.ellipse(mask, outer_ellipse, 255, -1)
            cv2.ellipse(mask, inner_ellipse, 0, -1)
            return mask
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка создания crown mask")
            raise

    @staticmethod
    def apply_mask(gray: np.ndarray, mask: np.ndarray) -> np.ndarray:
        try:
            return cv2.bitwise_and(gray, gray, mask=mask)
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка применения маски")
            raise

    def create_stripe(
        self,
        masked_gray: np.ndarray,
        outer_ellipse,
        inner_ellipse,
        rect_height: int,
    ) -> np.ndarray:
        try:
            width = max(1, int(self._underfill_rect_width))
            height = max(1, int(rect_height))
            stripe = np.zeros((height, width), dtype=np.uint8)

            outer_radius = max(outer_ellipse[1][0], outer_ellipse[1][1]) / 2.0
            inner_radius = max(inner_ellipse[1][0], inner_ellipse[1][1]) / 2.0
            mean_radius = (outer_radius + inner_radius) / 2.0
            center = (int(outer_ellipse[0][0]), int(outer_ellipse[0][1]))

            if self._sin_table is None or self._cos_table is None:
                self.initialize_trig_tables()

            self.get_stripe_img(
                masked_gray,
                stripe,
                self._sin_table,
                self._cos_table,
                center,
                int(mean_radius),
                masked_gray.shape[1],
                masked_gray.shape[0],
                width,
                height,
                self._inner_offset,
            )
            return stripe
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка создания stripe")
            raise

    def build_signal(self, stripe: np.ndarray, rect_height: int) -> np.ndarray:
        try:
            width = max(1, int(self._underfill_rect_width))
            height = max(1, int(rect_height))
            signal = np.zeros(width, dtype=np.float32)
            self.get_w_statistics(stripe, signal, width, height)
            return signal
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка построения сигнала")
            raise

    @staticmethod
    def draw_result(draw_frame: np.ndarray, ellipse, defect: bool) -> None:
        try:
            color = (0, 0, 255) if defect else (0, 255, 0)
            cv2.ellipse(draw_frame, ellipse, color, 2)
        except Exception:
            logger.exception("CapUnderFillUtils - ошибка рисования результата")

    def analyze_underfill_fft(self, signal: np.ndarray) -> bool:
        try:
            width = max(1, int(self._underfill_rect_width))
            if signal is None or len(signal) < width:
                return False

            data = np.asarray(signal[:width], dtype=np.float64).copy()
            data -= data.mean()

            spectrum = np.fft.fft(data)

            min_harmonic = int(max(1, self._corrugations_count_for_under_fill - 2))
            max_harmonic = int(
                min(width // 2, self._corrugations_count_for_under_fill + 2)
            )

            if min_harmonic > max_harmonic:
                return False

            magnitudes = np.abs(spectrum[min_harmonic : max_harmonic + 1])
            max_index = min_harmonic + int(np.argmax(magnitudes))

            if (
                max_index >= self._corrugations_count_for_under_fill - 1
                and max_index <= self._corrugations_count_for_under_fill + 1
            ):
                return False
            return True
        except Exception:
            logger.exception("AnalyzeUnderfillFFT - ошибка FFT")
            return False

    @staticmethod
    def get_w_statistics(src: np.ndarray, dst: np.ndarray, w: int, h: int) -> None:
        dst[:] = 0
        h_eff = min(h, src.shape[0])
        w_eff = min(w, src.shape[1])
        if h_eff <= 0 or w_eff <= 0:
            return
        dst[:w_eff] = src[:h_eff, :w_eff].sum(axis=0, dtype=np.float32)

    @staticmethod
    def get_stripe_img(
        src: np.ndarray,
        dst: np.ndarray,
        sin_table: np.ndarray,
        cos_table: np.ndarray,
        center: tuple[int, int],
        radius: int,
        w: int,
        h: int,
        width: int,
        height: int,
        inner_offset: int,
    ) -> None:
        hr = radius - height
        cx, cy = center

        for j in range(height):
            r = hr + j + inner_offset
            x = sin_table[:width] * r + cx
            y = cos_table[:width] * r + cy
            dst[j, :width] = CapUnderfillDefectUtils._bilinear_sample(src, x, y, w, h)

    @staticmethod
    def _bilinear_sample(
        img: np.ndarray, x: np.ndarray, y: np.ndarray, w: int, h: int
    ) -> np.ndarray:
        x0 = np.floor(x).astype(np.int32)
        y0 = np.floor(y).astype(np.int32)

        valid = (x0 >= 0) & (y0 >= 0) & (x0 < w - 1) & (y0 < h - 1)
        out = np.zeros(x.shape[0], dtype=np.uint8)
        if not np.any(valid):
            return out

        xv = x[valid]
        yv = y[valid]
        x0v = x0[valid]
        y0v = y0[valid]
        dx = xv - x0v
        dy = yv - y0v

        p1 = img[y0v, x0v].astype(np.float32)
        p2 = img[y0v, x0v + 1].astype(np.float32)
        p3 = img[y0v + 1, x0v].astype(np.float32)
        p4 = img[y0v + 1, x0v + 1].astype(np.float32)

        interpolated = (
            (1 - dx) * (1 - dy) * p1
            + dx * (1 - dy) * p2
            + (1 - dx) * dy * p3
            + dx * dy * p4
        )
        out[valid] = np.clip(np.rint(interpolated), 0, 255).astype(np.uint8)
        return out

    @staticmethod
    def bilinear_8bit(img: np.ndarray, x: float, y: float, w: int, h: int) -> int:
        u = int(x)
        v = int(y)
        if u < 0 or v < 0 or u >= w - 1 or v >= h - 1:
            return 0

        dx = x - u
        dy = y - v

        p1 = float(img[v, u])
        p2 = float(img[v, u + 1])
        p3 = float(img[v + 1, u])
        p4 = float(img[v + 1, u + 1])

        interpolated = (
            (1 - dx) * (1 - dy) * p1
            + dx * (1 - dy) * p2
            + (1 - dx) * dy * p3
            + dx * dy * p4
        )
        return int(np.clip(round(interpolated), 0, 255))

    @staticmethod
    def nonlinear_background_decolorization(
        img: np.ndarray,
        caps_color: int,
        decolorize_background: bool,
        normalize_brightness: bool,
        preserve_details: bool,
    ) -> None:
        """Порт вызова из C# Underfill.

        В исходном C# метод находится в CapContourUtils и вызывается с
        параметрами (capsColor, decolorizeBackground, normalizeBrightness,
        preserveDetails). Реализация сохраняет совместимый интерфейс;
        если в проекте появится каноническая версия, этот метод можно заменить.
        """
        if img is None or img.size == 0:
            return

        if img.ndim == 3 and img.shape[2] == 3:
            n_white = max(1, int(caps_color))
            scaled = (img.astype(np.uint16) * 255) // n_white
            np.clip(scaled, 0, 255, out=scaled)
            corrected = scaled.astype(np.uint8)

            if decolorize_background:
                gray = cv2.cvtColor(corrected, cv2.COLOR_BGR2GRAY)
                corrected = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

            if normalize_brightness:
                ycrcb = cv2.cvtColor(corrected, cv2.COLOR_BGR2YCrCb)
                y, cr, cb = cv2.split(ycrcb)
                if preserve_details:
                    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                    y = clahe.apply(y)
                else:
                    y = cv2.equalizeHist(y)
                corrected = cv2.cvtColor(cv2.merge((y, cr, cb)), cv2.COLOR_YCrCb2BGR)

            img[:] = corrected
        elif img.ndim == 2:
            n_white = max(1, int(caps_color))
            scaled = (img.astype(np.uint16) * 255) // n_white
            img[:] = np.clip(scaled, 0, 255).astype(np.uint8)
            if normalize_brightness:
                if preserve_details:
                    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                    img[:] = clahe.apply(img)
                else:
                    img[:] = cv2.equalizeHist(img)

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

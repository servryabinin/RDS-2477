"""Адаптеры над существующими ImageProcessing.DefectProcessor классами."""
from __future__ import annotations

import numpy as np

from ImageProcessing.ContourProcessor import CapContourResult
from ImageProcessing.DefectProcessor import (
    CapInclusionDefectUtils,
    CapObloyDefectUtils,
    CapOvalityDefectUtils,
    CapPaintDefectUtils,
    CapUnderfillDefectUtils,
)
from Settings.detector import DetectorSettings

from .base import DefectDetector


class OvalityAdapter(DefectDetector):
    def check(self, image, gray, draw, contour_result, settings) -> bool:
        util = CapOvalityDefectUtils(settings.ovality)
        return util.check_ovality(gray, image, draw, cap_contour=contour_result.contour, raise_errors=True)


class InclusionAdapter(DefectDetector):
    def check(self, image, gray, draw, contour_result, settings) -> bool:
        util = CapInclusionDefectUtils(settings.inclusion)
        return util.check_for_inclusions(gray, image, draw, cap_contour=contour_result.contour, raise_errors=True)


class PaintAdapter(DefectDetector):
    def check(self, image, gray, draw, contour_result, settings) -> bool:
        util = CapPaintDefectUtils(settings.paint)
        return util.check_for_paint_defects(gray, image, draw, cap_contour=contour_result.contour, raise_errors=True)


class ObloyAdapter(DefectDetector):
    def check(self, image, gray, draw, contour_result, settings) -> bool:
        util = CapObloyDefectUtils(settings.obloy)
        return util.check_for_obloy_defects(
            gray, image, draw, cap_contour=contour_result.contour,
            blur_channel1=contour_result.blur1,
            blur_channel2=contour_result.blur2,
            raise_errors=True,
        )


class UnderfillAdapter(DefectDetector):
    def check(self, image, gray, draw, contour_result, settings) -> bool:
        util = CapUnderfillDefectUtils(settings.underfill)
        return util.check_for_under_fill_defects(
            gray, image, draw, cap_contour=contour_result.contour, raise_errors=True
        )

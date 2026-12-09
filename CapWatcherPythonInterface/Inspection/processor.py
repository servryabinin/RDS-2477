"""Обработка одного кадра через контур и включённые детекторы."""
from __future__ import annotations

import time

import cv2
import numpy as np

from Enums import CAMERA_TYPES, CameraType, DefectStatus, DefectType
from ImageProcessing.ContourProcessor import CapContourUtils
from ImageProcessing.DefectProcessor import (
    CapInclusionDefectUtils,
    CapObloyDefectUtils,
    CapOvalityDefectUtils,
    CapPaintDefectUtils,
    CapUnderfillDefectUtils,
)
from Settings.detector import DetectorSettings
from Settings.recipe import RecipeSettings

from .models import CameraInspectionResult, DefectCheckResult


class CameraFrameProcessor:
    """Стратегия текущего проекта: общий контур и детекторы для всех ракурсов.

    Когда появятся алгоритмы боковой камеры, этот класс можно заменить
    стратегией по CameraType без изменения сборщика крышки.
    """

    def process(
        self,
        lid_id: int,
        camera: CameraType,
        image: np.ndarray,
        recipe: RecipeSettings,
        detectors: DetectorSettings,
        enabled: set[DefectType],
    ) -> CameraInspectionResult:
        started = time.perf_counter_ns()
        annotated = image.copy()
        checks: dict[DefectType, DefectCheckResult] = {}
        contour_found = False
        error = ""
        try:
            contour_result = CapContourUtils(recipe.to_cap_params()).get_cap_contour(image)
            if contour_result is None or not contour_result.has_contour:
                error = "Не найден контур крышки"
            else:
                contour_found = True
                contour = contour_result.contour
                annotated = image.copy()
                cv2.drawContours(annotated, [contour], -1, (0, 0, 255), 2)
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                detector_specs = (
                    (DefectType.OVALITY, CapOvalityDefectUtils(detectors.ovality),
                     lambda util: util.check_ovality(gray, image, annotated, cap_contour=contour, raise_errors=True)),
                    (DefectType.INCLUSION, CapInclusionDefectUtils(detectors.inclusion),
                     lambda util: util.check_for_inclusions(gray, image, annotated, cap_contour=contour, raise_errors=True)),
                    (DefectType.INPAINT, CapPaintDefectUtils(detectors.paint),
                     lambda util: util.check_for_paint_defects(gray, image, annotated, cap_contour=contour, raise_errors=True)),
                    (DefectType.OBLOY, CapObloyDefectUtils(detectors.obloy),
                     lambda util: util.check_for_obloy_defects(
                         gray, image, annotated, cap_contour=contour,
                         blur_channel1=contour_result.blur1,
                         blur_channel2=contour_result.blur2,
                         cap_radius_mask=contour_result.mask,
                         raise_errors=True,
                     )),
                    (DefectType.UNDERFILL, CapUnderfillDefectUtils(detectors.underfill),
                     lambda util: util.check_for_under_fill_defects(gray, image, annotated, cap_contour=contour, raise_errors=True)),
                )
                for defect, util, run in detector_specs:
                    if defect not in enabled:
                        continue
                    check_started = time.perf_counter_ns()
                    try:
                        defect_found = bool(run(util))
                        status = DefectStatus.NG if defect_found else DefectStatus.OK
                        check_error = ""
                    except Exception as exc:  # noqa: BLE001
                        status, check_error = DefectStatus.NG, str(exc)
                    checks[defect] = DefectCheckResult(
                        defect, status,
                        (time.perf_counter_ns() - check_started) / 1_000_000,
                        check_error,
                    )
                    if check_error:
                        error = f"{defect.label}: {check_error}"
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        return CameraInspectionResult(
            lid_id, camera, checks, contour_found, elapsed,
            image.copy(), annotated, error,
        )


class CameraProcessorRegistry:
    """Выбирает алгоритмическую стратегию по типу камеры.

    Пока для шести камер зарегистрирована общая реализация из проекта.
    Отдельную боковую реализацию можно подключить к FRONT_CAMERA_* без
    изменений сбора кадров, статистики и выдачи качества.
    """

    def __init__(self) -> None:
        self._processors = {camera: CameraFrameProcessor() for camera in CAMERA_TYPES}

    def process(self, lid_id, camera, image, recipe, detectors, enabled):
        return self._processors[camera].process(
            lid_id, camera, image, recipe, detectors, enabled
        )

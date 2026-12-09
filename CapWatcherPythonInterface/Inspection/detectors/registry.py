"""Выбирает адаптер алгоритма для конкретного DefectType."""
from __future__ import annotations

import time

import cv2
import numpy as np

from Enums import CAMERA_TYPES, CameraType, DefectStatus, DefectType
from ImageProcessing.ContourProcessor import CapContourResult
from Settings.detector import DetectorSettings

from ..models import DefectCheckResult
from .adapters import InclusionAdapter, ObloyAdapter, OvalityAdapter, PaintAdapter, UnderfillAdapter
from .base import DefectDetector


class DetectorRegistry:
    def __init__(self) -> None:
        factories = {
            DefectType.OVALITY: OvalityAdapter,
            DefectType.INCLUSION: InclusionAdapter,
            DefectType.INPAINT: PaintAdapter,
            DefectType.OBLOY: ObloyAdapter,
            DefectType.UNDERFILL: UnderfillAdapter,
        }
        self._adapters: dict[CameraType, dict[DefectType, DefectDetector]] = {
            camera: {defect: factory() for defect, factory in factories.items()}
            for camera in CAMERA_TYPES
        }

    def set_adapter(self, camera: CameraType, defect: DefectType, adapter: DefectDetector) -> None:
        """Позволяет назначить специализированную проверку для одной камеры."""
        self._adapters[camera][defect] = adapter

    def check_enabled(
        self, camera: CameraType, image: np.ndarray, contour_result: CapContourResult,
        settings: DetectorSettings, enabled: frozenset[DefectType] | set[DefectType],
        draw: np.ndarray,
    ) -> dict[DefectType, DefectCheckResult]:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        results = {}
        for defect in DefectType:
            if defect not in enabled:
                continue
            started = time.perf_counter_ns()
            try:
                found = self._adapters[camera][defect].check(
                    image, gray, draw, contour_result, settings
                )
                status, error = (DefectStatus.NG if found else DefectStatus.OK), ""
            except Exception as exc:  # noqa: BLE001
                status, error = DefectStatus.NG, str(exc)
            results[defect] = DefectCheckResult(
                defect, status, (time.perf_counter_ns() - started) / 1_000_000, error
            )
        return results

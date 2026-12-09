"""Обработка кадра одной камеры: контур, детекторы и измерение времени."""
from __future__ import annotations

import time

import cv2
import numpy as np

from Enums import CAMERA_TYPES, CameraType

from .config import CameraInspectionConfig
from .contours import CameraContourRegistry
from .detectors import DetectorRegistry
from .models import CameraInspectionResult, FramePacket


class CameraFrameProcessor:
    def __init__(self, contours: CameraContourRegistry, detectors: DetectorRegistry) -> None:
        self.contours = contours
        self.detectors = detectors

    def process(
        self, packet: FramePacket, config: CameraInspectionConfig,
    ) -> CameraInspectionResult:
        lid_id = packet.sequence
        camera = packet.camera
        image = packet.image
        started = time.perf_counter_ns()
        annotated = image.copy()
        contour_found = False
        error = ""
        checks = {}
        try:
            contour_result = self.contours.for_camera(camera).find(image, config.recipe)
            if contour_result is None or not contour_result.has_contour:
                error = "Не найден контур крышки"
            else:
                contour_found = True
                cv2.drawContours(annotated, [contour_result.contour], -1, (0, 0, 255), 2)
                checks = self.detectors.check_enabled(
                    camera, image, contour_result, config.detectors,
                    config.enabled_defects, annotated,
                )
                failures = [check for check in checks.values() if check.error]
                if failures:
                    error = "; ".join(f"{check.defect.label}: {check.error}" for check in failures)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        return CameraInspectionResult(
            lid_id, camera, checks, contour_found, elapsed, image.copy(), annotated,
            error, packet.captured_monotonic_ns,
        )


class CameraProcessorRegistry:
    """Назначает процессор кадра по CameraType."""

    def __init__(self) -> None:
        contours = CameraContourRegistry()
        detectors = DetectorRegistry()
        self._processors = {
            camera: CameraFrameProcessor(contours, detectors)
            for camera in CAMERA_TYPES
        }

    def process(self, packet: FramePacket, config: CameraInspectionConfig):
        return self._processors[packet.camera].process(packet, config)

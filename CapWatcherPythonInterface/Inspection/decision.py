"""Правило итогового качества крышки и кода для ПР-модуля."""
from __future__ import annotations

from .models import LidInspectionResult, LidStatus


class QualityDecision:
    GOOD = 1
    BAD = 2

    def decide(self, lid: LidInspectionResult, incomplete: bool) -> LidInspectionResult:
        expected = lid.expected_cameras
        complete_views = bool(expected) and expected.issubset(lid.cameras)
        is_incomplete = incomplete or not complete_views
        is_good = (
            not is_incomplete
            and all(not lid.cameras[camera].is_ng for camera in expected)
        )
        lid.status = LidStatus.INCOMPLETE if is_incomplete else LidStatus.COMPLETE
        lid.quality_code = (
            None if is_incomplete
            else self.GOOD if is_good else self.BAD
        )
        lid.processing_sum_ms = sum(camera.processing_ms for camera in lid.cameras.values())
        return lid

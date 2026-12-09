"""Правило итогового качества крышки и кода для ПР-модуля."""
from __future__ import annotations

from Enums import CAMERA_TYPES

from .models import LidInspectionResult, LidStatus


class QualityDecision:
    GOOD = 1
    BAD = 2

    def decide(self, lid: LidInspectionResult, incomplete: bool) -> LidInspectionResult:
        complete_views = len(lid.cameras) == len(CAMERA_TYPES)
        is_good = (
            not incomplete
            and complete_views
            and all(result is not None and not result.is_ng for result in lid.cameras.values())
        )
        lid.status = LidStatus.INCOMPLETE if incomplete else LidStatus.COMPLETE
        lid.quality_code = self.GOOD if is_good else self.BAD
        lid.processing_sum_ms = sum(camera.processing_ms for camera in lid.cameras.values())
        return lid

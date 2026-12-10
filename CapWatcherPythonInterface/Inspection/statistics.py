"""Общая и покамерная статистика инспекции."""
from __future__ import annotations

from dataclasses import dataclass, field

from Enums import CAMERA_TYPES, CameraType, DefectType, DefectStatus

from .models import CameraInspectionResult, LidInspectionResult, LidStatus


@dataclass
class ScopeStatistics:
    total: int = 0
    ok: int = 0
    ng: int = 0
    processing_ms: float = 0.0
    defect_counts: dict[DefectType, int] = field(default_factory=dict)
    defect_times_ms: dict[DefectType, float] = field(default_factory=dict)
    defect_attempts: dict[DefectType, int] = field(default_factory=dict)
    lids_total: int = 0
    lids_ok: int = 0
    lids_ng: int = 0
    lids_incomplete: int = 0
    lid_processing_ms: float = 0.0

    def __post_init__(self) -> None:
        for defect in DefectType:
            self.defect_counts.setdefault(defect, 0)
            self.defect_times_ms.setdefault(defect, 0.0)
            self.defect_attempts.setdefault(defect, 0)


class StatisticsService:
    def __init__(self) -> None:
        self.cameras = {camera: ScopeStatistics() for camera in CAMERA_TYPES}
        self.overall = ScopeStatistics()

    def record_camera(self, result: CameraInspectionResult) -> None:
        scope = self.cameras[result.camera]
        self._record_frame(scope, result)
        self._record_frame(self.overall, result, update_defect_times=False)

    @staticmethod
    def _record_frame(
        scope: ScopeStatistics, result: CameraInspectionResult,
        *, update_defect_times: bool = True,
    ) -> None:
        scope.total += 1
        scope.processing_ms = result.processing_ms
        if result.is_ng:
            scope.ng += 1
        else:
            scope.ok += 1
        if update_defect_times:
            for defect in DefectType:
                scope.defect_times_ms[defect] = 0.0
        for defect, check in result.checks.items():
            scope.defect_attempts[defect] += 1
            if update_defect_times:
                scope.defect_times_ms[defect] = check.elapsed_ms
            if check.status is DefectStatus.NG:
                scope.defect_counts[defect] += 1

    def record_lid(self, result: LidInspectionResult) -> None:
        if result.status is LidStatus.INCOMPLETE:
            self.overall.lids_incomplete += 1
            return
        self.overall.lids_total += 1
        self.overall.lid_processing_ms = result.processing_sum_ms
        latest_defect_times = {defect: 0.0 for defect in DefectType}
        for camera_result in result.cameras.values():
            for defect, check in camera_result.checks.items():
                latest_defect_times[defect] += check.elapsed_ms
        self.overall.defect_times_ms.update(latest_defect_times)
        if result.quality_code == 1:
            self.overall.lids_ok += 1
        else:
            self.overall.lids_ng += 1

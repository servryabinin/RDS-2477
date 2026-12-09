"""Модели данных конвейера инспекции."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from Enums import CameraType, DefectStatus, DefectType


class LidStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"


@dataclass(frozen=True)
class FramePacket:
    camera: CameraType
    image: np.ndarray
    sequence: int
    captured_monotonic_ns: int


@dataclass
class DefectCheckResult:
    defect: DefectType
    status: DefectStatus
    elapsed_ms: float
    error: str = ""


@dataclass
class CameraInspectionResult:
    lid_id: int
    camera: CameraType
    checks: dict[DefectType, DefectCheckResult]
    contour_found: bool
    processing_ms: float
    image: np.ndarray
    annotated_image: np.ndarray
    error: str = ""
    captured_monotonic_ns: int = 0

    @property
    def is_ng(self) -> bool:
        return bool(self.error) or not self.contour_found or any(
            check.status is DefectStatus.NG for check in self.checks.values()
        )


@dataclass
class LidInspectionResult:
    lid_id: int
    cameras: dict[CameraType, CameraInspectionResult] = field(default_factory=dict)
    expected_cameras: frozenset[CameraType] = field(default_factory=frozenset)
    status: LidStatus = LidStatus.PENDING
    quality_code: int | None = None
    quality_output_enabled: bool = False
    elapsed_ms: float = 0.0
    processing_sum_ms: float = 0.0
    errors: list[str] = field(default_factory=list)

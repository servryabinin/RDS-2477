"""Сборка результатов инспекции кадров в результаты крышек."""

from .coordinator import InspectionCoordinator
from .models import CameraInspectionResult, DefectCheckResult, FramePacket, LidInspectionResult
from .statistics import StatisticsService

__all__ = [
    "InspectionCoordinator", "StatisticsService", "CameraInspectionResult",
    "DefectCheckResult", "FramePacket", "LidInspectionResult",
]

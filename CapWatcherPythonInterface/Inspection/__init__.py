"""Сборка результатов инспекции кадров в результаты крышек."""

from .engine import InspectionEngine
from .models import CameraInspectionResult, DefectCheckResult, LidInspectionResult

__all__ = ["InspectionEngine", "CameraInspectionResult", "DefectCheckResult", "LidInspectionResult"]

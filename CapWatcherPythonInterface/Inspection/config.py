"""Неизменяемый снимок выбранных настроек для активной инспекции."""
from __future__ import annotations

from dataclasses import dataclass

from Enums import CameraType, DefectType
from Settings.detector import DetectorSettings
from Settings.recipe import RecipeSettings


@dataclass(frozen=True)
class CameraInspectionConfig:
    recipe: RecipeSettings
    detectors: DetectorSettings
    enabled_defects: frozenset[DefectType]


@dataclass(frozen=True)
class InspectionConfigSnapshot:
    cameras: dict[CameraType, CameraInspectionConfig]

    def for_camera(self, camera: CameraType) -> CameraInspectionConfig:
        return self.cameras[camera]

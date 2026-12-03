"""Модель и хранилище настроек детекторов."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from ImageProcessing.ContourProcessor import CapType
from ImageProcessing.DefectProcessor import (
    InclusionDefectSettings,
    ObloyDefectSettings,
    OvalityDefectSettings,
    PaintDefectSettings,
    UnderfillDefectSettings,
)

from .camera import CameraType
from .folders import DETECTOR_SETTINGS_FOLDER
from .json_store import JsonSettingsStore, sanitize_file_stem


def _int(data: Mapping[str, Any], key: str, default: int) -> int:
    try:
        return int(data.get(key, default))
    except (TypeError, ValueError):
        return default


def _float(data: Mapping[str, Any], key: str, default: float) -> float:
    try:
        return float(data.get(key, default))
    except (TypeError, ValueError):
        return default


def _bool(data: Mapping[str, Any], key: str, default: bool) -> bool:
    value = data.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return default


@dataclass
class DetectorSettings:
    """Полные настройки детекторов для одной камеры."""

    name: str = "Стандартные настройки"
    camera_type: CameraType = CameraType.BOTTOM_CAMERA_1
    ovality: OvalityDefectSettings = field(default_factory=OvalityDefectSettings)
    inclusion: InclusionDefectSettings = field(default_factory=InclusionDefectSettings)
    paint: PaintDefectSettings = field(default_factory=PaintDefectSettings)
    obloy: ObloyDefectSettings = field(default_factory=ObloyDefectSettings)
    underfill: UnderfillDefectSettings = field(default_factory=UnderfillDefectSettings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "Name": self.name,
            "CameraType": self.camera_type.code,
            "Ovality": {
                "OvalityThreshold": self.ovality.ovality_threshold,
            },
            "Inclusion": {
                "CoefCapRadiusInclusion": self.inclusion.coef_cap_radius_inclusion,
                "AdaptiveType": self.inclusion.adaptive_type,
                "ThresholdType": self.inclusion.threshold_type,
                "BlockSize": self.inclusion.block_size,
                "C": self.inclusion.c,
                "MorphShape": self.inclusion.morph_shape,
                "MorphType": self.inclusion.morph_type,
                "KernelSize": self.inclusion.kernel_size,
                "MorphIterations": self.inclusion.morph_iterations,
                "MinAreaInclusion": self.inclusion.min_area_inclusion,
                "MaxAreaInclusion": self.inclusion.max_area_inclusion,
                "InclusionThreshold": self.inclusion.inclusion_threshold,
            },
            "Paint": {
                "MinAreaInpaintDefect": self.paint.min_area_inpaint_defect,
                "MinInpaintWhiteThreshold": self.paint.min_inpaint_white_threshold,
                "SMin": self.paint.s_min,
                "SMax": self.paint.s_max,
                "VMin": self.paint.v_min,
                "VMax": self.paint.v_max,
            },
            "Obloy": {
                "CapFlashOffset": self.obloy.cap_flash_offset,
                "NoiseContourArea": self.obloy.noise_contour_area,
                "MorphShape": self.obloy.morph_shape,
                "MorphType": self.obloy.morph_type,
                "KernelSize": self.obloy.kernel_size,
                "MorphIterations": self.obloy.morph_iterations,
                "MinAreaObloy": self.obloy.min_area_obloy,
            },
            "Underfill": {
                "CapsColor": self.underfill.caps_color,
                "CapType": self.underfill.cap_type.name,
                "GreenThreshold": self.underfill.green_threshold,
                "CoefCapRadiusUnderFill": self.underfill.coef_cap_radius_under_fill,
                "RectHeightCoef": self.underfill.rect_height_coef,
                "InnerOffset": self.underfill.inner_offset,
                "UnderfillRectWidth": self.underfill.underfill_rect_width,
                "CorrugationsCountForUnderFill": self.underfill.corrugations_count_for_under_fill,
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "DetectorSettings":
        camera_type = _camera_type_from_dict(data)
        ovality = data.get("Ovality", {})
        inclusion = data.get("Inclusion", {})
        paint = data.get("Paint", {})
        obloy = data.get("Obloy", {})
        underfill = data.get("Underfill", {})
        return cls(
            name=str(data.get("Name") or "Стандартные настройки"),
            camera_type=camera_type,
            ovality=OvalityDefectSettings(
                ovality_threshold=_float(ovality, "OvalityThreshold", 0.96),
            ),
            inclusion=InclusionDefectSettings(
                coef_cap_radius_inclusion=_float(inclusion, "CoefCapRadiusInclusion", 0.95),
                adaptive_type=_int(inclusion, "AdaptiveType", 0),
                threshold_type=_int(inclusion, "ThresholdType", 1),
                block_size=_int(inclusion, "BlockSize", 21),
                c=_float(inclusion, "C", 2.0),
                morph_shape=_int(inclusion, "MorphShape", 2),
                morph_type=_int(inclusion, "MorphType", 2),
                kernel_size=_int(inclusion, "KernelSize", 3),
                morph_iterations=_int(inclusion, "MorphIterations", 1),
                min_area_inclusion=_float(inclusion, "MinAreaInclusion", 10.0),
                max_area_inclusion=_float(inclusion, "MaxAreaInclusion", 1000.0),
                inclusion_threshold=_float(inclusion, "InclusionThreshold", 0.5),
            ),
            paint=PaintDefectSettings(
                min_area_inpaint_defect=_float(paint, "MinAreaInpaintDefect", 10.0),
                min_inpaint_white_threshold=_float(paint, "MinInpaintWhiteThreshold", 200.0),
                s_min=_float(paint, "SMin", 0.0),
                s_max=_float(paint, "SMax", 0.5),
                v_min=_float(paint, "VMin", 0.3),
                v_max=_float(paint, "VMax", 1.0),
            ),
            obloy=ObloyDefectSettings(
                cap_flash_offset=_float(obloy, "CapFlashOffset", 5.0),
                noise_contour_area=_float(obloy, "NoiseContourArea", 10.0),
                morph_shape=_int(obloy, "MorphShape", 2),
                morph_type=_int(obloy, "MorphType", 2),
                kernel_size=_int(obloy, "KernelSize", 3),
                morph_iterations=_int(obloy, "MorphIterations", 1),
                min_area_obloy=_float(obloy, "MinAreaObloy", 10.0),
            ),
            underfill=UnderfillDefectSettings(
                caps_color=_int(underfill, "CapsColor", 128),
                cap_type=_cap_type_from_value(underfill.get("CapType", CapType.WHITE.name)),
                green_threshold=_int(underfill, "GreenThreshold", 40),
                coef_cap_radius_under_fill=_float(underfill, "CoefCapRadiusUnderFill", 0.8),
                rect_height_coef=_float(underfill, "RectHeightCoef", 0.5),
                inner_offset=_int(underfill, "InnerOffset", 5),
                underfill_rect_width=_int(underfill, "UnderfillRectWidth", 100),
                corrugations_count_for_under_fill=_float(
                    underfill, "CorrugationsCountForUnderFill", 48.0
                ),
            ),
        )


class DetectorSettingsRepository:
    """Хранит настройки детекторов в JSON-файлах с префиксом камеры."""

    def __init__(self, folder: str | Path | None = None) -> None:
        self.store = JsonSettingsStore(folder or DETECTOR_SETTINGS_FOLDER)

    @property
    def folder(self) -> Path:
        return self.store.folder

    def ensure(self) -> Path:
        return self.store.ensure()

    def file_stem(self, settings: DetectorSettings) -> str:
        return sanitize_file_stem(f"{settings.camera_type.code}_{settings.name.strip()}")

    def save(self, settings: DetectorSettings) -> Path:
        return self.store.save(self.file_stem(settings), settings.to_dict())

    def exists(self, camera_type: CameraType, name: str) -> bool:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return self.store.exists(stem)

    def load(self, camera_type: CameraType, name: str) -> DetectorSettings:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return DetectorSettings.from_dict(self.store.load(stem))

    def list_for_camera(self, camera_type: CameraType) -> list[DetectorSettings]:
        prefix = f"{camera_type.code}_"
        settings: list[DetectorSettings] = []
        for stem in self.store.list_stems(prefix):
            try:
                data = self.store.load(stem)
            except (OSError, TypeError, ValueError):
                continue
            data.setdefault("Name", stem[len(prefix):])
            settings.append(DetectorSettings.from_dict(data))
        return sorted(settings, key=lambda item: item.name.casefold())


def _camera_type_from_dict(data: Mapping[str, Any]) -> CameraType:
    value = data.get("CameraType")
    if isinstance(value, str) and value:
        try:
            return CameraType.from_code(value)
        except ValueError:
            pass
    return CameraType.BOTTOM_CAMERA_1


def _cap_type_from_value(value: Any) -> CapType:
    if isinstance(value, CapType):
        return value
    if isinstance(value, str):
        try:
            return CapType[value]
        except KeyError:
            for cap_type in CapType:
                if cap_type.value == value:
                    return cap_type
    return CapType.WHITE

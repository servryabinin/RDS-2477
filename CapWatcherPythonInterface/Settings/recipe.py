"""Модель и хранилище настроек рецептов."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from ImageProcessing.ContourProcessor.contour import CapRecipeParams
from ImageProcessing.ContourProcessor.enums import CapType

from .camera import CameraType
from .json_store import JsonSettingsStore, sanitize_file_stem

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RECIPE_SETTINGS_FOLDER = PROJECT_ROOT / "RecipeSettingsFolder"


@dataclass
class RecipeSettings:
    """Полные настройки рецепта для одной камеры."""

    name: str = "DefaultRecipe"
    camera_type: CameraType = CameraType.BOTTOM_CAMERA_1
    caps_color: int = 100
    window: int = 5
    morph_size: int = 3
    morph_size2: int = 3
    camera_saturation: int = 128
    contour_correction_color: float = 1.15
    cap_type: CapType = CapType.WHITE
    green_threshold: int = 40
    camera_saturation_black_or_brown: int = 128
    median_filter: int = 3
    canny_threshold: int = 3
    contour_correction_black_or_brown: float = 1.15

    def to_dict(self) -> dict[str, Any]:
        """Сериализует настройки в JSON-совместимый словарь."""
        return {
            "Name": self.name,
            "CameraType": self.camera_type.code,
            "CapsColor": self.caps_color,
            "Window": self.window,
            "MorphSize": self.morph_size,
            "MorphSize2": self.morph_size2,
            "CameraSaturation": self.camera_saturation,
            "ContourCorrectionColor": self.contour_correction_color,
            "CapType": self.cap_type.name,
            "GreenThreshold": self.green_threshold,
            "CameraSaturationBlackOrBrown": self.camera_saturation_black_or_brown,
            "MedianFilter": self.median_filter,
            "CannyThreshold": self.canny_threshold,
            "ContourCorrectionBlackOrBrown": self.contour_correction_black_or_brown,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RecipeSettings":
        """Читает настройки и поддерживает старые JSON с boolean-флагами."""
        cap_type = _cap_type_from_dict(data)
        camera_type = _camera_type_from_dict(data)
        morph_size = int(data.get("MorphSize", 3))
        return cls(
            name=str(data.get("Name") or "DefaultRecipe"),
            camera_type=camera_type,
            caps_color=int(data.get("CapsColor", 100)),
            window=int(data.get("Window", 5)),
            morph_size=morph_size,
            morph_size2=int(data.get("MorphSize2", morph_size)),
            camera_saturation=int(data.get("CameraSaturation", 128)),
            contour_correction_color=float(
                data.get("ContourCorrectionColor", 1.15)
            ),
            cap_type=cap_type,
            green_threshold=_clamp_int(data.get("GreenThreshold", 40), 0, 255),
            camera_saturation_black_or_brown=int(
                data.get("CameraSaturationBlackOrBrown", 128)
            ),
            median_filter=int(data.get("MedianFilter", 3)),
            canny_threshold=int(data.get("CannyThreshold", 3)),
            contour_correction_black_or_brown=float(
                data.get("ContourCorrectionBlackOrBrown", 1.15)
            ),
        )

    def to_cap_params(self) -> CapRecipeParams:
        """Преобразует сохранённые настройки в параметры алгоритма контура."""
        return CapRecipeParams(
            caps_color=self.caps_color,
            window=self.window,
            morph_size=self.morph_size,
            saturation_color=self.camera_saturation,
            contour_correction_color=self.contour_correction_color,
            cap_type=self.cap_type,
            green_threshold=self.green_threshold,
            saturation_black_or_brown=self.camera_saturation_black_or_brown,
            median_filter=self.median_filter,
            canny_threshold=self.canny_threshold,
            contour_correction_black_or_brown=self.contour_correction_black_or_brown,
        )


class RecipeSettingsRepository:
    """Хранит рецепты в JSON-файлах с префиксом камеры."""

    def __init__(self, folder: str | Path | None = None) -> None:
        self.store = JsonSettingsStore(folder or RECIPE_SETTINGS_FOLDER)

    @property
    def folder(self) -> Path:
        return self.store.folder

    def ensure(self) -> Path:
        return self.store.ensure()

    def file_stem(self, settings: RecipeSettings) -> str:
        return sanitize_file_stem(
            f"{settings.camera_type.code}_{settings.name.strip()}"
        )

    def save(self, settings: RecipeSettings) -> Path:
        return self.store.save(self.file_stem(settings), settings.to_dict())

    def exists(self, camera_type: CameraType, name: str) -> bool:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return self.store.exists(stem)

    def load(self, camera_type: CameraType, name: str) -> RecipeSettings:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return RecipeSettings.from_dict(self.store.load(stem))

    def list_for_camera(self, camera_type: CameraType) -> list[RecipeSettings]:
        prefix = f"{camera_type.code}_"
        settings: list[RecipeSettings] = []
        for stem in self.store.list_stems(prefix):
            try:
                data = self.store.load(stem)
            except (OSError, TypeError, ValueError):
                continue
            data.setdefault("Name", stem[len(prefix):])
            settings.append(RecipeSettings.from_dict(data))
        return sorted(settings, key=lambda item: item.name.casefold())


def _cap_type_from_dict(data: Mapping[str, Any]) -> CapType:
    value = data.get("CapType")
    if isinstance(value, str):
        try:
            return CapType[value]
        except KeyError:
            for cap_type in CapType:
                if cap_type.value == value:
                    return cap_type
    if data.get("IsBlackOrBrown"):
        return CapType.BLACK_OR_BROWN
    if data.get("IsGreen"):
        return CapType.GREEN
    if data.get("IsYellow"):
        return CapType.YELLOW
    if data.get("IsColored"):
        return CapType.COLORED
    return CapType.WHITE


def _camera_type_from_dict(data: Mapping[str, Any]) -> CameraType:
    value = data.get("CameraType")
    if isinstance(value, str) and value:
        try:
            return CameraType.from_code(value)
        except ValueError:
            pass
    return CameraType.BOTTOM_CAMERA_1


def _clamp_int(value: Any, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, int(value)))

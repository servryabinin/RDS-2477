"""Настройки приложения и переиспользуемое JSON-хранилище."""
from .camera import CAMERA_TYPES, CameraType
from .defects import DefectType
from .detector import DetectorSettings, DetectorSettingsRepository
from .folders import (
    DETECTOR_SETTINGS_FOLDER,
    PROJECT_ROOT,
    RECIPE_SETTINGS_FOLDER,
)
from .json_store import JsonSettingsStore, sanitize_file_stem
from .recipe import RecipeSettings, RecipeSettingsRepository
from .save_flow import (
    DETECTOR_SETTINGS_KIND,
    RECIPE_SETTINGS_KIND,
    SettingsKind,
    SettingsSaveFlow,
)

__all__ = [
    "CAMERA_TYPES",
    "CameraType",
    "DETECTOR_SETTINGS_FOLDER",
    "DETECTOR_SETTINGS_KIND",
    "DefectType",
    "DetectorSettings",
    "DetectorSettingsRepository",
    "JsonSettingsStore",
    "PROJECT_ROOT",
    "RECIPE_SETTINGS_FOLDER",
    "RECIPE_SETTINGS_KIND",
    "RecipeSettings",
    "RecipeSettingsRepository",
    "SettingsKind",
    "SettingsSaveFlow",
    "sanitize_file_stem",
]

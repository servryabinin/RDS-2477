"""Настройки приложения и переиспользуемое JSON-хранилище."""
from Enums import CAMERA_TYPES, DEFAULT_CAMERA, CameraKind, CameraType, DefectType

from .camera import CameraSettings, CameraSettingsRepository
from .detector import DetectorSettings, DetectorSettingsRepository
from .folders import (
    CAMERA_SETTINGS_FOLDER,
    DETECTOR_SETTINGS_FOLDER,
    MODULE_SETTINGS_FOLDER,
    PROJECT_ROOT,
    RECIPE_SETTINGS_FOLDER,
)
from .json_store import JsonSettingsStore, sanitize_file_stem
from .local_config import CAMERA_CONFIG_FILE, LocalConfig
from .module import ModuleSettings, ModuleSettingsRepository
from .recipe import RecipeSettings, RecipeSettingsRepository
from .save_flow import (
    CAMERA_SETTINGS_KIND,
    DETECTOR_SETTINGS_KIND,
    MODULE_SETTINGS_KIND,
    RECIPE_SETTINGS_KIND,
    SettingsKind,
    SettingsSaveFlow,
)

__all__ = [
    "CAMERA_CONFIG_FILE",
    "CAMERA_SETTINGS_FOLDER",
    "CAMERA_SETTINGS_KIND",
    "CAMERA_TYPES",
    "DEFAULT_CAMERA",
    "CameraKind",
    "CameraSettings",
    "CameraSettingsRepository",
    "CameraType",
    "DETECTOR_SETTINGS_FOLDER",
    "DETECTOR_SETTINGS_KIND",
    "DefectType",
    "DetectorSettings",
    "DetectorSettingsRepository",
    "JsonSettingsStore",
    "LocalConfig",
    "MODULE_SETTINGS_FOLDER",
    "MODULE_SETTINGS_KIND",
    "ModuleSettings",
    "ModuleSettingsRepository",
    "PROJECT_ROOT",
    "RECIPE_SETTINGS_FOLDER",
    "RECIPE_SETTINGS_KIND",
    "RecipeSettings",
    "RecipeSettingsRepository",
    "SettingsKind",
    "SettingsSaveFlow",
    "sanitize_file_stem",
]

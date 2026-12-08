"""Пути к папкам с настройками приложения."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_ROOT = Path(__file__).resolve().parent
RECIPE_SETTINGS_FOLDER = SETTINGS_ROOT / "RecipeSettingsFolder"
DETECTOR_SETTINGS_FOLDER = SETTINGS_ROOT / "DetectorSettingsFolder"
CAMERA_SETTINGS_FOLDER = SETTINGS_ROOT / "CameraSettingsFolder"
MODULE_SETTINGS_FOLDER = SETTINGS_ROOT / "ModuleSettingsFolder"

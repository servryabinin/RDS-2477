"""Пути к папкам с настройками приложения."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RECIPE_SETTINGS_FOLDER = PROJECT_ROOT / "RecipeSettingsFolder"
DETECTOR_SETTINGS_FOLDER = PROJECT_ROOT / "DetectorSettingsFolder"

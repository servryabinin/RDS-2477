"""Модель и хранилище настроек параметров камер."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from Enums import CameraType

from .folders import CAMERA_SETTINGS_FOLDER
from .json_store import JsonSettingsStore, sanitize_file_stem


def _json_value(value: Any) -> Any:
    """Приводит значение GenICam к типу, который можно записать в JSON."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


@dataclass
class CameraSettings:
    """Сохранённый набор значений параметров одной камеры."""

    name: str = "Стандартные настройки"
    camera_type: CameraType = CameraType.BOTTOM_CAMERA_1
    parameters: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Сериализует настройки в JSON-совместимый словарь."""
        return {
            "Name": self.name,
            "CameraType": self.camera_type.code,
            "Parameters": {
                str(node_id): _json_value(value)
                for node_id, value in self.parameters.items()
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CameraSettings":
        """Читает настройки, поддерживая ранние варианты имени ключа."""
        raw_parameters = data.get("Parameters", data.get("Values", {}))
        parameters: dict[str, Any] = {}
        if isinstance(raw_parameters, Mapping):
            parameters = {
                str(node_id): _json_value(value)
                for node_id, value in raw_parameters.items()
            }

        camera_type = CameraType.BOTTOM_CAMERA_1
        raw_camera = data.get("CameraType")
        if isinstance(raw_camera, str) and raw_camera:
            try:
                camera_type = CameraType.from_code(raw_camera)
            except ValueError:
                pass

        return cls(
            name=str(data.get("Name") or "Стандартные настройки"),
            camera_type=camera_type,
            parameters=parameters,
        )


class CameraSettingsRepository:
    """Хранит настройки камер в JSON-файлах с префиксом камеры."""

    def __init__(self, folder: str | Path | None = None) -> None:
        self.store = JsonSettingsStore(folder or CAMERA_SETTINGS_FOLDER)

    @property
    def folder(self) -> Path:
        return self.store.folder

    def ensure(self) -> Path:
        return self.store.ensure()

    def file_stem(self, settings: CameraSettings) -> str:
        return sanitize_file_stem(
            f"{settings.camera_type.code}_{settings.name.strip()}"
        )

    def save(self, settings: CameraSettings) -> Path:
        return self.store.save(self.file_stem(settings), settings.to_dict())

    def exists(self, camera_type: CameraType, name: str) -> bool:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return self.store.exists(stem)

    def load(self, camera_type: CameraType, name: str) -> CameraSettings:
        stem = sanitize_file_stem(f"{camera_type.code}_{name.strip()}")
        return CameraSettings.from_dict(self.store.load(stem))

    def list_for_camera(self, camera_type: CameraType) -> list[CameraSettings]:
        prefix = f"{camera_type.code}_"
        settings: list[CameraSettings] = []
        for stem in self.store.list_stems(prefix):
            try:
                data = self.store.load(stem)
            except (OSError, TypeError, ValueError):
                continue
            data.setdefault("Name", stem[len(prefix):])
            settings.append(CameraSettings.from_dict(data))
        return sorted(settings, key=lambda item: item.name.casefold())

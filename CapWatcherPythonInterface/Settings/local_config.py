"""Локальная конфигурация камер: соответствие типа камеры и серийного номера."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from Enums import CAMERA_TYPES, CameraType

from .folders import PROJECT_ROOT

CAMERA_CONFIG_FILE = PROJECT_ROOT / "local_config.json"

DEFAULT_CAMERA_SERIALS: dict[str, str] = {
    camera.code: "" for camera in CAMERA_TYPES
}


class LocalConfig:
    """Читает `local_config.json` и отдаёт серийник для каждой камеры.

    Формат файла — плоский JSON-объект, где ключ — код камеры
    (`BottomCamera1`), значение — серийный номер устройства (`Vir69449765`).
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else CAMERA_CONFIG_FILE
        self._serials: dict[CameraType, str] = {
            camera: "" for camera in CAMERA_TYPES
        }
        self.load()

    def load(self) -> dict[CameraType, str]:
        self._ensure_file()
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}

        # Поддерживаем и плоский формат, и вариант с обёрткой "cameras".
        cameras = data.get("cameras", data)
        if not isinstance(cameras, dict):
            cameras = {}

        serials: dict[CameraType, str] = {}
        for camera in CAMERA_TYPES:
            raw = cameras.get(camera.code, "")
            if isinstance(raw, (str, int)):
                serials[camera] = str(raw).strip()
            else:
                serials[camera] = ""
        self._serials = serials
        return dict(self._serials)

    def _ensure_file(self) -> None:
        """Создаёт файл с заготовкой, если его ещё нет."""
        if self.path.exists():
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(
                DEFAULT_CAMERA_SERIALS, ensure_ascii=False, indent=2
            ) + "\n"
            self.path.write_text(payload, encoding="utf-8")
        except OSError:
            # Конфигурация не критична: при ошибке работаем без серийников.
            pass

    @property
    def camera_serials(self) -> Mapping[CameraType, str]:
        return dict(self._serials)

    def serial_for(self, camera: CameraType) -> str:
        """Возвращает серийный номер камеры (пустая строка — не настроена)."""
        return self._serials.get(camera, "")

    def configured_cameras(self) -> tuple[CameraType, ...]:
        return tuple(
            camera for camera in CAMERA_TYPES if self._serials.get(camera)
        )

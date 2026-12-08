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
        self._selections: dict[CameraType, dict[str, str]] = {
            camera: {} for camera in CAMERA_TYPES
        }
        self._active_module: dict[str, str] = {}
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
        module = data.get("module", {})
        if not isinstance(module, dict):
            module = {}
        self._active_module = {
            "type": str(module.get("type", "")),
            "profile": str(module.get("profile", "")),
        }

        # Поддерживаем и плоский формат, и вариант с обёрткой "cameras".
        cameras = data.get("cameras", data)
        if not isinstance(cameras, dict):
            cameras = {}

        serials: dict[CameraType, str] = {}
        for camera in CAMERA_TYPES:
            raw = cameras.get(camera.code, "")
            if isinstance(raw, dict):
                raw = raw.get("serial", "")
            if isinstance(raw, (str, int)):
                serials[camera] = str(raw).strip()
            else:
                serials[camera] = ""
        selections: dict[CameraType, dict[str, str]] = {}
        for camera in CAMERA_TYPES:
            raw = cameras.get(camera.code, "")
            selected = raw.get("selected", {}) if isinstance(raw, dict) else {}
            selections[camera] = dict(selected) if isinstance(selected, dict) else {}
        self._serials = serials
        self._selections = selections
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

    def selection_for(self, camera: CameraType, kind: str) -> str | None:
        return self._selections.get(camera, {}).get(kind) or None

    def set_selection(
        self, camera: CameraType, kind: str, name: str | None
    ) -> None:
        if name:
            self._selections.setdefault(camera, {})[kind] = name
        else:
            self._selections.setdefault(camera, {}).pop(kind, None)
        self.save()

    def set_selections(
        self, camera: CameraType, selections: Mapping[str, str | None]
    ) -> None:
        current = self._selections.setdefault(camera, {})
        for kind, name in selections.items():
            if name:
                current[kind] = name
            else:
                current.pop(kind, None)
        self.save()

    @property
    def active_module_selection(self) -> Mapping[str, str]:
        return dict(self._active_module)

    def set_active_module(self, module_type: str, profile: str) -> None:
        self._active_module = {"type": module_type, "profile": profile}
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"module": dict(self._active_module)}
        payload.update({
            camera.code: {
                "serial": self._serials.get(camera, ""),
                "selected": dict(self._selections.get(camera, {})),
            }
            for camera in CAMERA_TYPES
        })
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def configured_cameras(self) -> tuple[CameraType, ...]:
        return tuple(
            camera for camera in CAMERA_TYPES if self._serials.get(camera)
        )

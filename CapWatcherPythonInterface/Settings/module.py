"""Модель и хранилище профилей модулей отбраковки."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .folders import MODULE_SETTINGS_FOLDER
from .json_store import JsonSettingsStore, sanitize_file_stem


@dataclass
class ModuleSettings:
    """Профиль соединения и параметров модуля."""

    name: str = "Профиль 1"
    module_type: str = "Овен ПР-205"
    connection_type: str = "TCP"
    ip_address: str = "192.168.1.10"
    port: int = 502
    serial_port: str = "COM1"
    modbus_address: int = 1
    serial_baudrate: int = 9600
    serial_parity: str = "N"
    camera_mappings: dict[str, dict[str, int]] = field(default_factory=dict)
    rejector_enabled: bool = True
    sound_enabled: bool = False
    rejector_enabled_register: int = 0
    sound_enabled_register: int = 0
    rejector_distance_ticks: int = 0
    rejector_register: int = 0
    quality_register: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "Name": self.name,
            "ModuleType": self.module_type,
            "ConnectionType": self.connection_type,
            "IpAddress": self.ip_address,
            "Port": self.port,
            "SerialPort": self.serial_port,
            "ModbusAddress": self.modbus_address,
            "SerialBaudrate": self.serial_baudrate,
            "SerialParity": self.serial_parity,
            "CameraMappings": self.camera_mappings,
            "Rejector": {
                "DistanceTicks": self.rejector_distance_ticks,
                "Register": self.rejector_register,
                "Enabled": self.rejector_enabled,
                "EnabledRegister": self.rejector_enabled_register,
            },
            "SoundEnabled": self.sound_enabled,
            "SoundEnabledRegister": self.sound_enabled_register,
            "QualityRegister": self.quality_register,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ModuleSettings":
        mappings = data.get("CameraMappings", {})
        if not isinstance(mappings, Mapping):
            mappings = {}
        camera_mappings: dict[str, dict[str, int]] = {}
        for camera, values in mappings.items():
            if not isinstance(values, Mapping):
                continue
            camera_mappings[str(camera)] = {
                "DistanceTicks": _int(values.get("DistanceTicks"), 0),
                "Register": _int(values.get("Register"), 0),
            }
        rejector = data.get("Rejector", {})
        if not isinstance(rejector, Mapping):
            rejector = {}
        module_type = str(data.get("ModuleType") or "Овен ПР-205")
        default_baudrate, default_parity = (
            (19200, "E") if "PROMPOWER" in module_type.upper() else (9600, "N")
        )
        return cls(
            name=str(data.get("Name") or "Профиль 1"),
            module_type=module_type,
            connection_type=str(data.get("ConnectionType") or "TCP"),
            ip_address=str(data.get("IpAddress") or "192.168.1.10"),
            port=max(1, min(65535, _int(data.get("Port"), 502))),
            serial_port=str(data.get("SerialPort") or "COM1"),
            modbus_address=max(0, min(247, _int(data.get("ModbusAddress"), 1))),
            serial_baudrate=max(300, min(921600, _int(data.get("SerialBaudrate"), default_baudrate))),
            serial_parity=_parity(data.get("SerialParity") or default_parity),
            camera_mappings=camera_mappings,
            rejector_enabled=_bool(rejector.get("Enabled"), True),
            sound_enabled=_bool(data.get("SoundEnabled"), False),
            rejector_enabled_register=_int(rejector.get("EnabledRegister"), 0),
            sound_enabled_register=_int(data.get("SoundEnabledRegister"), 0),
            rejector_distance_ticks=_int(rejector.get("DistanceTicks"), 0),
            rejector_register=_int(rejector.get("Register"), 0),
            quality_register=_int(data.get("QualityRegister"), 0),
        )


class ModuleSettingsRepository:
    """Хранит именованные профили модулей в JSON-файлах."""

    def __init__(self, folder: str | Path | None = None) -> None:
        self.store = JsonSettingsStore(folder or MODULE_SETTINGS_FOLDER)

    @property
    def folder(self) -> Path:
        return self.store.folder

    def ensure(self) -> Path:
        return self.store.ensure()

    @staticmethod
    def _stem(module_type: str, name: str) -> str:
        return sanitize_file_stem(f"{module_type}_{name.strip()}")

    def save(self, settings: ModuleSettings) -> Path:
        return self.store.save(
            self._stem(settings.module_type, settings.name), settings.to_dict()
        )

    def exists(self, module_type: str, name: str) -> bool:
        return self.store.exists(self._stem(module_type, name))

    def load(self, module_type: str, name: str) -> ModuleSettings:
        return ModuleSettings.from_dict(
            self.store.load(self._stem(module_type, name))
        )

    def list_for_module(self, module_type: str) -> list[ModuleSettings]:
        prefix = sanitize_file_stem(f"{module_type}_")
        items: list[ModuleSettings] = []
        for stem in self.store.list_stems(prefix):
            try:
                data = self.store.load(stem)
            except (OSError, TypeError, ValueError):
                continue
            data.setdefault("Name", stem[len(prefix):])
            items.append(ModuleSettings.from_dict(data))
        return sorted(items, key=lambda settings: settings.name.casefold())


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().casefold()
        if lowered in {"true", "1", "yes", "on", "да"}:
            return True
        if lowered in {"false", "0", "no", "off", "нет"}:
            return False
    return default


def _parity(value: Any) -> str:
    value = str(value or "N").upper()
    return value if value in {"N", "E", "O"} else "N"

"""Базовый интерфейс модулей отбраковки."""
from __future__ import annotations

import ipaddress
from abc import ABC, abstractmethod

from Settings.module import ModuleSettings

from ..Protocols import create_protocol
from ..Protocols.protocol_type import ProtocolType


class AbstractModule(ABC):
    """Единый интерфейс конфигурации и применения профилей модулей."""

    module_type: str

    def __init__(self, protocol_type: ProtocolType) -> None:
        self.protocol_type = protocol_type
        self.settings: ModuleSettings | None = None
        self.protocol = None
        self.connected = False

    @abstractmethod
    def apply_settings(self, settings: ModuleSettings) -> None:
        """Применяет профиль к экземпляру модуля."""

    def connect(self, settings: ModuleSettings | None = None) -> None:
        """Подключает модуль по типу протокола из его профиля."""
        profile = settings or self.settings
        if profile is None:
            raise RuntimeError("Перед подключением примените профиль модуля")
        self.disconnect()
        protocol = create_protocol(self.protocol_type)
        options = {"timeout": 2.0}
        if self.protocol_type in (ProtocolType.TCP, ProtocolType.UDP):
            try:
                ipaddress.ip_address(profile.ip_address.strip())
            except ValueError as exc:
                raise ValueError(
                    f"Некорректный IP-адрес модуля: {profile.ip_address}"
                ) from exc
            options.update(host=profile.ip_address.strip(), port=profile.port)
        else:
            if not profile.serial_port.strip():
                raise ValueError("Укажите COM-порт для выбранного соединения")
            options.update(
                port=profile.serial_port,
                baudrate=profile.serial_baudrate,
                bytesize=8,
                parity=profile.serial_parity,
                stopbits=1,
            )
        protocol.connect(**options)
        self.settings = profile
        self.protocol = protocol
        self.connected = True

    def disconnect(self) -> None:
        """Закрывает транспорт, если модуль был подключён."""
        protocol, self.protocol = self.protocol, None
        self.connected = False
        if protocol is not None:
            protocol.disconnect()

    def write_register(self, register: int, value: int) -> None:
        """Записывает holding-регистр через выбранный Modbus-транспорт."""
        if not self.connected or self.protocol is None:
            raise ConnectionError("Модуль не подключён")
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        self.protocol.write_register(
            register, value, unit_id=self.settings.modbus_address
        )

    def write_quality_code(self, value: int) -> None:
        """Записывает результат крышки: 1 — ОК, 2 — NG."""
        if value not in (1, 2):
            raise ValueError("Код качества должен быть 1 (ОК) или 2 (NG)")
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        if self.settings.quality_register <= 0:
            raise ValueError("В профиле модуля не задан регистр качества")
        self.write_register(self.settings.quality_register, value)

    def write_camera_quality(self, camera: str, value: int | bool) -> None:
        """Передаёт значение качества по регистру, заданному для камеры."""
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        mapping = self.settings.camera_mappings.get(camera)
        if mapping is None:
            raise KeyError(f"Для камеры «{camera}» не задан регистр")
        self.write_register(mapping["Register"], int(value))

    def write_camera_distance(self, camera: str) -> None:
        """Записывает заданную в профиле дистанцию конкретной камеры."""
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        mapping = self.settings.camera_mappings.get(camera)
        if mapping is None:
            raise KeyError(f"Для камеры «{camera}» не задан регистр")
        self.write_register(mapping["Register"], mapping["DistanceTicks"])

    def write_rejector_distance(self) -> None:
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        self.write_register(
            self.settings.rejector_register, self.settings.rejector_distance_ticks
        )

    def set_rejector_enabled(self, enabled: bool) -> None:
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        self.write_register(
            self.settings.rejector_enabled_register,
            int(enabled),
        )

    def set_sound_enabled(self, enabled: bool) -> None:
        if self.settings is None:
            raise RuntimeError("Профиль модуля не применён")
        self.write_register(
            self.settings.sound_enabled_register, int(enabled)
        )

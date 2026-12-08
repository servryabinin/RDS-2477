"""Базовый интерфейс модулей отбраковки."""
from __future__ import annotations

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
            options.update(host=profile.ip_address, port=profile.port)
        else:
            if not profile.serial_port.strip():
                raise ValueError("Укажите COM-порт для выбранного соединения")
            options.update(port=profile.serial_port)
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

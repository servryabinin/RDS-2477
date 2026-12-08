"""Базовый интерфейс модулей отбраковки."""
from __future__ import annotations

from abc import ABC, abstractmethod

from Settings.module import ModuleSettings

from ..Protocols.protocol_type import ProtocolType


class AbstractModule(ABC):
    """Единый интерфейс конфигурации и применения профилей модулей."""

    module_type: str

    def __init__(self, protocol_type: ProtocolType) -> None:
        self.protocol_type = protocol_type
        self.settings: ModuleSettings | None = None

    @abstractmethod
    def apply_settings(self, settings: ModuleSettings) -> None:
        """Применяет профиль к экземпляру модуля."""

    def disconnect(self) -> None:
        """Закрывает транспорт, если модуль был подключён."""

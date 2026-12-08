"""Транспорт UDP. Кадрирование регистров задаётся конкретным модулем."""
from typing import Any

from ..base import AbstractProtocol
from ..protocol_type import ProtocolType


class UDPProtocol(AbstractProtocol):
    protocol_type = ProtocolType.UDP.value

    def connect(self, **options: Any) -> None:
        raise NotImplementedError("Для UDP требуется реализация кадров протокола модуля")

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        pass

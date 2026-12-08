"""Транспорт USB. Низкоуровневый драйвер выбирается конкретным устройством."""
from typing import Any

from ..base import AbstractProtocol
from ..protocol_type import ProtocolType


class USBProtocol(AbstractProtocol):
    protocol_type = ProtocolType.USB.value

    def connect(self, **options: Any) -> None:
        raise NotImplementedError("Для USB требуется драйвер конкретного устройства")

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        pass

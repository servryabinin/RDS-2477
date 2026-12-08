"""Транспорт RS-232. Драйвер порта подключается конкретной реализацией."""
from typing import Any

from ..base import AbstractProtocol
from ..protocol_type import ProtocolType


class RS232Protocol(AbstractProtocol):
    protocol_type = ProtocolType.RS_232.value

    def connect(self, **options: Any) -> None:
        raise NotImplementedError("Для RS-232 требуется драйвер последовательного порта")

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        pass

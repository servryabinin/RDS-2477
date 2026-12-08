"""Типы соединений с модулями."""
from enum import Enum


class ProtocolType(str, Enum):
    TCP = "TCP"
    UDP = "UDP"
    USB = "USB"
    RS_232 = "RS-232"
    RS_485 = "RS-485"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def from_value(cls, value: str) -> "ProtocolType":
        for protocol_type in cls:
            if value in (protocol_type.value, protocol_type.name):
                return protocol_type
        raise ValueError(f"Неизвестный протокол соединения: {value}")

"""Общая реализация открытия COM-порта для USB, RS-232 и RS-485."""
from __future__ import annotations

from typing import Any

from .base import AbstractProtocol


class SerialPortProtocol(AbstractProtocol):
    def connect(self, **options: Any) -> None:
        try:
            import serial
        except ImportError as exc:
            raise ConnectionError(
                "Для USB/RS-232/RS-485 установите пакет pyserial"
            ) from exc
        self._serial = serial.Serial(
            port=str(options["port"]),
            baudrate=int(options.get("baudrate", 9600)),
            timeout=float(options.get("timeout", 2.0)),
        )

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        connection = getattr(self, "_serial", None)
        if connection is not None:
            connection.close()
            self._serial = None

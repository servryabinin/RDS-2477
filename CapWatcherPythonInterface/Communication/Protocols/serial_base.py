"""Общая реализация открытия COM-порта для USB, RS-232 и RS-485."""
from __future__ import annotations

import threading
from typing import Any

from .base import AbstractProtocol
from .modbus import rtu_write_request, validate_rtu_write_response, validate_write


class SerialPortProtocol(AbstractProtocol):
    def __init__(self) -> None:
        self._lock = threading.Lock()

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
            bytesize=int(options.get("bytesize", 8)),
            parity=str(options.get("parity", "N")),
            stopbits=float(options.get("stopbits", 1)),
            timeout=float(options.get("timeout", 2.0)),
        )

    def write_register(self, register: int, value: int, *, unit_id: int = 1) -> None:
        register, value, unit_id = validate_write(register, value, unit_id)
        connection = getattr(self, "_serial", None)
        if connection is None or not connection.is_open:
            raise ConnectionError("Сначала откройте последовательный порт")
        with self._lock:
            connection.reset_input_buffer()
            connection.write(rtu_write_request(unit_id, register, value))
            connection.flush()
            first = connection.read(2)
            if len(first) != 2:
                raise ConnectionError("Нет ответа Modbus RTU от устройства")
            tail_length = 3 if first[1] == 0x86 else 6
            response = first + connection.read(tail_length)
            validate_rtu_write_response(response, unit_id, register, value)

    def disconnect(self) -> None:
        connection = getattr(self, "_serial", None)
        if connection is not None:
            connection.close()
            self._serial = None

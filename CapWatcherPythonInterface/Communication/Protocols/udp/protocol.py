"""UDP-соединение с модулем."""
import socket
import struct
import threading
from typing import Any

from ..base import AbstractProtocol
from ..modbus import tcp_write_request, validate_tcp_write_response, validate_write
from ..protocol_type import ProtocolType


class UDPProtocol(AbstractProtocol):
    protocol_type = ProtocolType.UDP.value

    def __init__(self) -> None:
        self._transaction_id = 0
        self._lock = threading.Lock()

    def connect(self, **options: Any) -> None:
        connection = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        connection.settimeout(float(options.get("timeout", 2.0)))
        try:
            connection.connect((str(options["host"]), int(options["port"])))
        except OSError:
            connection.close()
            raise
        self._socket = connection

    def write_register(self, register: int, value: int, *, unit_id: int = 1) -> None:
        """Передаёт Modbus TCP ADU датаграммой; это транспортный вариант UDP."""
        register, value, unit_id = validate_write(register, value, unit_id)
        connection = getattr(self, "_socket", None)
        if connection is None:
            raise ConnectionError("Сначала подключитесь к модулю по UDP")
        with self._lock:
            self._transaction_id = (self._transaction_id + 1) & 0xFFFF
            transaction_id = self._transaction_id
            connection.sendall(
                tcp_write_request(transaction_id, unit_id, register, value)
            )
            response = connection.recv(260)
            validate_tcp_write_response(
                response, transaction_id, unit_id, register, value
            )

    def disconnect(self) -> None:
        connection = getattr(self, "_socket", None)
        if connection is not None:
            connection.close()
            self._socket = None

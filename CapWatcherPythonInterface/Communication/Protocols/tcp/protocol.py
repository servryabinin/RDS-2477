"""TCP-соединение с модулем."""
import socket
import struct
import threading
from typing import Any

from ..base import AbstractProtocol
from ..modbus import tcp_write_request, validate_tcp_write_response, validate_write
from ..protocol_type import ProtocolType


class TCPProtocol(AbstractProtocol):
    protocol_type = ProtocolType.TCP.value

    def __init__(self) -> None:
        self._transaction_id = 0
        self._lock = threading.Lock()

    def connect(self, **options: Any) -> None:
        self._socket = socket.create_connection(
            (str(options["host"]), int(options["port"])),
            timeout=float(options.get("timeout", 2.0)),
        )

    def write_register(self, register: int, value: int, *, unit_id: int = 1) -> None:
        register, value, unit_id = validate_write(register, value, unit_id)
        connection = getattr(self, "_socket", None)
        if connection is None:
            raise ConnectionError("Сначала подключитесь к модулю по TCP")
        with self._lock:
            self._transaction_id = (self._transaction_id + 1) & 0xFFFF
            transaction_id = self._transaction_id
            connection.sendall(
                tcp_write_request(transaction_id, unit_id, register, value)
            )
            header = _recv_exact(connection, 7)
            length = struct.unpack(">H", header[4:6])[0]
            if length < 2:
                raise ConnectionError("Некорректная длина ответа Modbus TCP")
            response = header + _recv_exact(connection, length - 1)
            validate_tcp_write_response(
                response, transaction_id, unit_id, register, value
            )

    def disconnect(self) -> None:
        connection = getattr(self, "_socket", None)
        if connection is not None:
            connection.close()
            self._socket = None


def _recv_exact(connection: socket.socket, length: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < length:
        block = connection.recv(length - len(chunks))
        if not block:
            raise ConnectionError("Соединение с модулем закрыто во время Modbus-обмена")
        chunks.extend(block)
    return bytes(chunks)

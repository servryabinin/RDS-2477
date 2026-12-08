"""TCP-соединение с модулем."""
import socket
from typing import Any

from ..base import AbstractProtocol
from ..protocol_type import ProtocolType


class TCPProtocol(AbstractProtocol):
    protocol_type = ProtocolType.TCP.value

    def connect(self, **options: Any) -> None:
        self._socket = socket.create_connection(
            (str(options["host"]), int(options["port"])),
            timeout=float(options.get("timeout", 2.0)),
        )

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        connection = getattr(self, "_socket", None)
        if connection is not None:
            connection.close()
            self._socket = None

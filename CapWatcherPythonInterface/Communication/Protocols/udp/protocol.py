"""UDP-соединение с модулем."""
import socket
from typing import Any

from ..base import AbstractProtocol
from ..protocol_type import ProtocolType


class UDPProtocol(AbstractProtocol):
    protocol_type = ProtocolType.UDP.value

    def connect(self, **options: Any) -> None:
        connection = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        connection.settimeout(float(options.get("timeout", 2.0)))
        try:
            connection.connect((str(options["host"]), int(options["port"])))
        except OSError:
            connection.close()
            raise
        self._socket = connection

    def write_register(self, register: int, value: int) -> None:
        raise NotImplementedError("Формат записи регистра задаётся модулем")

    def disconnect(self) -> None:
        connection = getattr(self, "_socket", None)
        if connection is not None:
            connection.close()
            self._socket = None

"""RS-485-соединение через COM-порт."""
from ..serial_base import SerialPortProtocol
from ..protocol_type import ProtocolType


class RS485Protocol(SerialPortProtocol):
    protocol_type = ProtocolType.RS_485.value

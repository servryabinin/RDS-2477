"""RS-232-соединение через COM-порт."""
from ..serial_base import SerialPortProtocol
from ..protocol_type import ProtocolType


class RS232Protocol(SerialPortProtocol):
    protocol_type = ProtocolType.RS_232.value

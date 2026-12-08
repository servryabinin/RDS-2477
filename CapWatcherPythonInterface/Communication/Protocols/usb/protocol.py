"""USB-соединение через виртуальный COM-порт устройства."""
from ..serial_base import SerialPortProtocol
from ..protocol_type import ProtocolType


class USBProtocol(SerialPortProtocol):
    protocol_type = ProtocolType.USB.value

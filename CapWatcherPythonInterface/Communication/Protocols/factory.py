"""Фабрика поддерживаемых транспортов."""
from .protocol_type import ProtocolType
from .tcp.protocol import TCPProtocol
from .udp.protocol import UDPProtocol
from .usb.protocol import USBProtocol
from .rs232.protocol import RS232Protocol
from .rs485.protocol import RS485Protocol


_PROTOCOLS = {
    ProtocolType.TCP: TCPProtocol,
    ProtocolType.UDP: UDPProtocol,
    ProtocolType.USB: USBProtocol,
    ProtocolType.RS_232: RS232Protocol,
    ProtocolType.RS_485: RS485Protocol,
}


def create_protocol(protocol_type: ProtocolType | str):
    if not isinstance(protocol_type, ProtocolType):
        protocol_type = ProtocolType.from_value(protocol_type)
    return _PROTOCOLS[protocol_type]()

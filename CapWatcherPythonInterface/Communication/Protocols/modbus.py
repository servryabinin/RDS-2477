"""Helpers for Modbus single holding-register writes."""
from __future__ import annotations

import struct


def validate_write(
    register: int, value: int, unit_id: int
) -> tuple[int, int, int]:
    register = int(register)
    value = int(value)
    unit_id = int(unit_id)
    if not 0 <= register <= 0xFFFF:
        raise ValueError("Адрес регистра должен быть в диапазоне 0..65535")
    if not 0 <= value <= 0xFFFF:
        raise ValueError("Значение регистра должно быть в диапазоне 0..65535")
    if not 1 <= unit_id <= 247:
        raise ValueError("Адрес устройства Modbus должен быть в диапазоне 1..247")
    return register, value, unit_id


def tcp_write_request(
    transaction_id: int, unit_id: int, register: int, value: int
) -> bytes:
    return struct.pack(">HHHBBHH", transaction_id, 0, 6, unit_id, 6, register, value)


def validate_tcp_write_response(
    response: bytes, transaction_id: int, unit_id: int, register: int, value: int
) -> None:
    if len(response) < 9:
        raise ConnectionError("Устройство вернуло неполный ответ Modbus TCP")
    received_id, protocol_id, length, received_unit = struct.unpack(
        ">HHHB", response[:7]
    )
    if received_id != transaction_id or protocol_id != 0 or received_unit != unit_id:
        raise ConnectionError("Ответ Modbus TCP не соответствует запросу")
    if length != len(response) - 6:
        raise ConnectionError("Некорректная длина ответа Modbus TCP")
    function = response[7]
    if function == 0x86:
        raise ConnectionError(f"Ошибка Modbus от устройства: код {response[8]}")
    if function != 6 or len(response) != 12:
        raise ConnectionError("Устройство вернуло некорректный ответ записи Modbus")
    echoed_register, echoed_value = struct.unpack(">HH", response[8:12])
    if (echoed_register, echoed_value) != (register, value):
        raise ConnectionError("Устройство подтвердило другие адрес/значение регистра")


def rtu_write_request(unit_id: int, register: int, value: int) -> bytes:
    frame = struct.pack(">BBHH", unit_id, 6, register, value)
    crc = modbus_crc(frame)
    return frame + struct.pack("<H", crc)


def modbus_crc(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return crc


def validate_rtu_write_response(
    response: bytes, unit_id: int, register: int, value: int
) -> None:
    if len(response) == 5 and response[1] == 0x86:
        if modbus_crc(response[:-2]) != struct.unpack("<H", response[-2:])[0]:
            raise ConnectionError("Неверная CRC в ответе Modbus RTU")
        raise ConnectionError(f"Ошибка Modbus от устройства: код {response[2]}")
    if len(response) != 8:
        raise ConnectionError("Устройство вернуло неполный ответ Modbus RTU")
    if modbus_crc(response[:-2]) != struct.unpack("<H", response[-2:])[0]:
        raise ConnectionError("Неверная CRC в ответе Modbus RTU")
    address, function, echoed_register, echoed_value = struct.unpack(
        ">BBHH", response[:6]
    )
    if (address, function, echoed_register, echoed_value) != (
        unit_id,
        6,
        register,
        value,
    ):
        raise ConnectionError("Ответ Modbus RTU не соответствует запросу")

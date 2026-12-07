"""Статус подключения оборудования."""
from __future__ import annotations

from enum import Enum


class ConnectionStatus(str, Enum):
    """Состояние физического подключения камеры."""

    CONNECTED = "Подключена"
    DISCONNECTED = "Не подключена"

    @property
    def label(self) -> str:
        return str(self.value)

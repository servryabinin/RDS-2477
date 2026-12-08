"""Базовый интерфейс транспортного протокола."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AbstractProtocol(ABC):
    """Одинаковый интерфейс для сетевых и последовательных соединений."""

    protocol_type: str

    @abstractmethod
    def connect(self, **options: Any) -> None:
        """Открывает соединение с устройством."""

    @abstractmethod
    def write_register(self, register: int, value: int, *, unit_id: int = 1) -> None:
        """Записывает значение в регистр устройства."""

    @abstractmethod
    def disconnect(self) -> None:
        """Закрывает соединение с устройством."""

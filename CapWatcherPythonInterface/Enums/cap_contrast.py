"""Контрастность цветной крышки."""
from __future__ import annotations

from enum import Enum


class CapContrast(Enum):
    """Контрастность цветной крышки."""

    NOT_SPECIFIED = "Не указана"
    LOW = "Слабоконтрастная (желтая, оранжевая и т.д.)"
    HIGH = "Сильноконтрастная (зеленая, синяя и т.д.)"

    @property
    def label(self) -> str:
        """Текст для выпадающего списка."""
        return self.value

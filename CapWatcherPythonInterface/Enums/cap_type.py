"""Тип крышки и вариант обработки её контура."""
from __future__ import annotations

from enum import Enum

from .cap_contrast import CapContrast


class CapType(Enum):
    """Тип крышки и вариант обработки её контура."""

    NOT_SELECTED = "Не выбрано"
    BLACK_OR_BROWN = "Черная/коричневая"
    WHITE = "Бесцветная (белая, серая и т.д.)"
    COLORED = "Цветная"
    YELLOW = CapContrast.LOW.label
    GREEN = CapContrast.HIGH.label

    @property
    def label(self) -> str:
        """Текст для выпадающего списка."""
        return self.value

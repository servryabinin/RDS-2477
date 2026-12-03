"""Перечисления для настройки поиска контура крышки."""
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


COLOR_CAP_TYPES: tuple[CapType, ...] = (
    CapType.COLORED,
    CapType.YELLOW,
    CapType.GREEN,
)

CAP_TYPE_OPTIONS: tuple[CapType, ...] = (
    CapType.NOT_SELECTED,
    CapType.BLACK_OR_BROWN,
    CapType.WHITE,
    CapType.COLORED,
)

CAP_CONTRAST_OPTIONS: tuple[CapContrast, ...] = (
    CapContrast.NOT_SPECIFIED,
    CapContrast.LOW,
    CapContrast.HIGH,
)


def resolve_cap_type(cap_type: CapType, contrast: CapContrast) -> CapType:
    """Превращает выбор типа и контраста в конкретный вариант обработки."""
    if cap_type is not CapType.COLORED:
        return cap_type
    if contrast is CapContrast.LOW:
        return CapType.YELLOW
    if contrast is CapContrast.HIGH:
        return CapType.GREEN
    return CapType.COLORED


def split_cap_type(cap_type: CapType) -> tuple[CapType, CapContrast]:
    """Разбирает сохранённый вариант обработки на тип и контраст для UI."""
    if cap_type is CapType.YELLOW:
        return CapType.COLORED, CapContrast.LOW
    if cap_type is CapType.GREEN:
        return CapType.COLORED, CapContrast.HIGH
    return cap_type, CapContrast.NOT_SPECIFIED

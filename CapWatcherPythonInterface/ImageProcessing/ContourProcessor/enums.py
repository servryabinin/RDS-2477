"""Перечисления и помощники для настройки поиска контура крышки."""
from __future__ import annotations

from Enums import CapContrast, CapType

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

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

    label: str
    is_colored: bool
    is_yellow: bool
    is_green: bool

    NOT_SELECTED = ("Не выбрано", False, False, False)
    BLACK_OR_BROWN = ("Черная/цветная", False, False, False)
    WHITE = ("Бесцветная (белая, серая и т.д.)", False, False, False)
    COLORED = ("Цветная", True, False, False)
    YELLOW = (CapContrast.LOW.label, True, True, False)
    GREEN = (CapContrast.HIGH.label, True, False, True)

    def __new__(
        cls,
        label: str,
        is_colored: bool = False,
        is_yellow: bool = False,
        is_green: bool = False,
    ) -> "CapType":
        obj = object.__new__(cls)
        obj._value_ = label
        obj.label = label
        obj.is_colored = is_colored
        obj.is_yellow = is_yellow
        obj.is_green = is_green
        return obj

    @property
    def is_black_or_brown(self) -> bool:
        """Нужно ли использовать алгоритм для чёрных/коричневых крышек."""
        return self is CapType.BLACK_OR_BROWN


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

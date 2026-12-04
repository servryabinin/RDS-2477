"""Типы дефектов и их строковые обозначения."""
from __future__ import annotations

from enum import Enum


class DefectType(str, Enum):
    """Перечисление дефектов детектирования."""

    OVALITY = "Овальность"
    INCLUSION = "Вкрапления"
    INPAINT = "Непрокрас"
    OBLOY = "Облой"
    UNDERFILL = "Недолив"

    @property
    def label(self) -> str:
        return str(self.value)

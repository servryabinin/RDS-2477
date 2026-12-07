"""Статус проверки дефекта."""
from __future__ import annotations

from enum import Enum


class DefectStatus(str, Enum):
    """Результат проверки отдельного дефекта."""

    NONE = "NONE"
    OK = "OK"
    NG = "NG"

    @property
    def text(self) -> str:
        return str(self.value)

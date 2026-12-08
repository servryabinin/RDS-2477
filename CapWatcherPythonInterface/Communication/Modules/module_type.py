"""Типы поддерживаемых модулей."""
from enum import Enum


class ModuleType(str, Enum):
    OVEN_PR_205 = "Овен ПР-205"
    PROMPOWER_PMP301_24A8 = "PROMPOWER PMP301-24A8"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def from_value(cls, value: str) -> "ModuleType":
        for module_type in cls:
            if value in (module_type.value, module_type.name):
                return module_type
        raise ValueError(f"Неизвестный тип модуля: {value}")

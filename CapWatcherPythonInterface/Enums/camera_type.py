"""Динамический каталог физических камер и их логических ролей."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CameraKind(str, Enum):
    TOP = "top"
    SIDE = "side"

    @classmethod
    def from_value(cls, value: str | CameraKind) -> CameraKind:
        if isinstance(value, cls):
            return value
        normalized = str(value).strip().lower()
        if normalized in {"top", "верхняя", "верхняя камера"}:
            return cls.TOP
        if normalized in {"side", "боковая", "боковая камера"}:
            return cls.SIDE
        raise ValueError(f"Неизвестный тип камеры: {value}")


@dataclass(frozen=True, eq=False)
class CameraType:
    """Одна назначенная камера. code является её постоянным ID."""

    code: str
    label: str
    kind: CameraKind = CameraKind.TOP

    @property
    def name(self) -> str:
        """Совместимость со старым Enum-кодом для legacy-интеграций."""
        return self.code.upper()

    @property
    def value(self) -> str:
        return self.code

    def __hash__(self) -> int:
        return hash(self.code)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, CameraType) and self.code == other.code

    @classmethod
    def from_code(cls, value: str) -> CameraType:
        for camera in CAMERA_TYPES:
            if camera.code == value or camera.name == value:
                return camera
        raise ValueError(f"Неизвестный тип камеры: {value}")


# Константы нужны настройкам по умолчанию и для чтения старых конфигураций.
DEFAULT_CAMERA = CameraType("Camera_unassigned", "Камера не назначена")
CAMERA_TYPES: list[CameraType] = []


def build_camera_catalog(records: list[dict]) -> list[CameraType]:
    """Создаёт каталог с последовательными именами по типу камеры."""
    counters = {CameraKind.TOP: 0, CameraKind.SIDE: 0}
    result = []
    for record in records:
        kind = CameraKind.from_value(record.get("kind", "top"))
        counters[kind] += 1
        default_label = (
            f"{'Верхняя' if kind is CameraKind.TOP else 'Боковая'} "
            f"камера {counters[kind]}"
        )
        label = str(record.get("label") or default_label)
        result.append(CameraType(str(record["id"]), label, kind))
    return result

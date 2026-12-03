"""Типы камер CapWatcher."""
from __future__ import annotations

from enum import Enum


class CameraType(Enum):
    """Камера и её человекочитаемое название."""

    BOTTOM_CAMERA_1 = ("BottomCamera1", "Верхняя камера 1")
    BOTTOM_CAMERA_2 = ("BottomCamera2", "Верхняя камера 2")
    FRONT_CAMERA_1 = ("FrontCamera1", "Боковая камера 1")
    FRONT_CAMERA_2 = ("FrontCamera2", "Боковая камера 2")
    FRONT_CAMERA_3 = ("FrontCamera3", "Боковая камера 3")
    FRONT_CAMERA_4 = ("FrontCamera4", "Боковая камера 4")

    def __new__(cls, code: str, label: str) -> "CameraType":
        obj = object.__new__(cls)
        obj._value_ = code
        obj.code = code
        obj.label = label
        return obj

    @classmethod
    def from_code(cls, value: str) -> "CameraType":
        """Находит камеру по коду или имени члена перечисления."""
        for camera in cls:
            if camera.code == value or camera.name == value:
                return camera
        raise ValueError(f"Неизвестный тип камеры: {value}")


CAMERA_TYPES: tuple[CameraType, ...] = tuple(CameraType)

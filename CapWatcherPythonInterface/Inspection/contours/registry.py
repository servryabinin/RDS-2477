"""Выбирает обработчик контура по типу камеры."""
from Enums import CAMERA_TYPES

from .side import SideContourProcessor
from .top import TopContourProcessor


class CameraContourRegistry:
    def __init__(self) -> None:
        top = TopContourProcessor()
        side = SideContourProcessor()
        self._processors = {
            camera: (side if camera.name.startswith("FRONT_") else top)
            for camera in CAMERA_TYPES
        }

    def for_camera(self, camera):
        return self._processors[camera]

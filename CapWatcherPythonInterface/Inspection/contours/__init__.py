"""Стратегии поиска контура для разных ракурсов."""

from .registry import CameraContourRegistry
from .side import SideContourProcessor
from .top import TopContourProcessor

__all__ = ["CameraContourRegistry", "SideContourProcessor", "TopContourProcessor"]

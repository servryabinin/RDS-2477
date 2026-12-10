"""Все перечисления проекта CapWatcher (по одному классу в файле)."""
from .camera_type import CAMERA_TYPES, DEFAULT_CAMERA, CameraKind, CameraType
from .cap_contrast import CapContrast
from .cap_type import CapType
from .connection_status import ConnectionStatus
from .defect_status import DefectStatus
from .defect_type import DefectType
from .stream_state import StreamState

__all__ = [
    "CAMERA_TYPES",
    "DEFAULT_CAMERA",
    "CameraKind",
    "CameraType",
    "CapContrast",
    "CapType",
    "ConnectionStatus",
    "DefectStatus",
    "DefectType",
    "StreamState",
]

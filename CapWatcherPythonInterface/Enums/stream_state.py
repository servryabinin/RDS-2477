"""Состояние видеопотока камеры."""
from __future__ import annotations

from enum import Enum


class StreamState(str, Enum):
    """Режим работы камеры: поток, анализ или остановка."""

    STREAMING = "Поток включен"
    STOPPED = "Поток выключен"
    ANALYSIS = "Анализ"

    @property
    def label(self) -> str:
        return str(self.value)

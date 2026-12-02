"""Работа с изображениями приложения."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def load_pixmap(name: str) -> QPixmap:
    """Загружает картинку из assets/ (пустой QPixmap, если файла нет)."""
    path = ASSETS_DIR / name
    if not path.exists():
        return QPixmap()
    return QPixmap(str(path))


class AspectImage(QLabel):
    """QLabel, который масштабирует картинку по размеру виджета без искажений.

    Размер виджета задаётся исключительно компоновкой (stretch), поэтому
    изображение всегда занимает доступную долю окна.
    """

    def __init__(self, pixmap: QPixmap | None = None, parent=None) -> None:
        super().__init__(parent)
        self._source = QPixmap()
        self.setObjectName("AspectImage")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        if pixmap is not None:
            self.setSourcePixmap(pixmap)

    def setSourcePixmap(self, pixmap: QPixmap) -> None:
        self._source = pixmap
        self._refresh()

    def clear_image(self) -> None:
        self._source = QPixmap()
        self.clear()

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        if self._source.isNull():
            return
        target = self.size()
        if target.width() <= 2 or target.height() <= 2:
            return
        scaled = self._source.scaled(
            target,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        super().setPixmap(scaled)

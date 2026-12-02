"""Работа с изображениями приложения."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def load_pixmap(name: str) -> QPixmap:
    """Загружает картинку из assets/ (пустой QPixmap, если файла нет)."""
    path = ASSETS_DIR / name
    if not path.exists():
        return QPixmap()
    return QPixmap(str(path))


def pixmap_from_array(image: np.ndarray | None) -> QPixmap:
    """Преобразует изображение OpenCV (BGR/BGRA или gray) в QPixmap."""
    if image is None or image.size == 0:
        return QPixmap()

    array = np.ascontiguousarray(image)
    if array.dtype != np.uint8:
        array = array.astype(np.uint8)

    if array.ndim == 2:
        height, width = array.shape
        qimage = QImage(
            array.data,
            width,
            height,
            width,
            QImage.Format.Format_Grayscale8,
        )
    elif array.ndim == 3 and array.shape[2] in (3, 4):
        height, width = array.shape[:2]
        rgb = np.ascontiguousarray(array[:, :, :3][:, :, ::-1])
        qimage = QImage(
            rgb.data,
            width,
            height,
            3 * width,
            QImage.Format.Format_RGB888,
        )
    else:
        raise ValueError(f"Неподдерживаемый формат изображения: {array.shape}")

    return QPixmap.fromImage(qimage.copy())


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

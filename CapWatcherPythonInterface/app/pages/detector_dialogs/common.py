"""Общее для окон настройки детекторов."""
from __future__ import annotations

from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QFileDialog,
    QMessageBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...assets import ASSETS_DIR, AspectImage, pixmap_from_array
from ...theme import MUTED, NG_COLOR, OK_COLOR, em
from ...widgets import button, caption


import cv2
from PySide6.QtWidgets import QComboBox

ADAPTIVE_THRESHOLD_TYPES = [("MEAN_C", cv2.ADAPTIVE_THRESH_MEAN_C), ("GAUSSIAN_C", cv2.ADAPTIVE_THRESH_GAUSSIAN_C)]
THRESHOLD_TYPES = [("BINARY", cv2.THRESH_BINARY), ("BINARY_INV", cv2.THRESH_BINARY_INV)]
MORPH_TYPES = [
    ("ERODE", cv2.MORPH_ERODE), ("DILATE", cv2.MORPH_DILATE), ("OPEN", cv2.MORPH_OPEN),
    ("CLOSE", cv2.MORPH_CLOSE), ("GRADIENT", cv2.MORPH_GRADIENT), ("TOPHAT", cv2.MORPH_TOPHAT),
    ("BLACKHAT", cv2.MORPH_BLACKHAT),
]
MORPH_SHAPES = [("RECT", cv2.MORPH_RECT), ("CROSS", cv2.MORPH_CROSS), ("ELLIPSE", cv2.MORPH_ELLIPSE)]


def enum_combo(options: list[tuple[str, int]], value: int | None = None) -> QComboBox:
    box = QComboBox()
    for name, val in options:
        box.addItem(name, val)
    if value is not None:
        idx = box.findData(value)
        if idx >= 0:
            box.setCurrentIndex(idx)
    return box


def combo_value(box: QComboBox, default: int = 0) -> int:
    data = box.currentData()
    return int(data) if data is not None else default


class DefectStatus(Enum):
    NONE = ("NONE", MUTED)
    OK = ("OK", OK_COLOR)
    NG = ("NG", NG_COLOR)

    @property
    def text(self) -> str:
        return self.value[0]

    @property
    def color(self) -> str:
        return self.value[1]


def status_label() -> QLabel:
    lbl = QLabel(DefectStatus.NONE.text)
    lbl.setObjectName("ResultBig")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"color: {MUTED};")
    lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    return lbl


def set_status(lbl: QLabel, status: DefectStatus) -> None:
    lbl.setText(status.text)
    lbl.setStyleSheet(f"color: {status.color}; font-size: 16pt; font-weight: 700;")


def read_image(path: str | Path) -> np.ndarray | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


class StageTile(QFrame):
    """Блок этапа: подпись, картинка, параметры — фиксированный размер."""

    def __init__(self, title: str, params_widget: QWidget | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("StageCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        layout.setSpacing(em(0.25))

        self.title = caption(title)
        layout.addWidget(self.title)

        self.image = AspectImage()
        self.image.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image.setMinimumSize(em(8), em(6))
        layout.addWidget(self.image, 1)

        self.params_widget = params_widget
        if params_widget is not None:
            params_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            layout.addWidget(params_widget)

    def set_image(self, image) -> None:
        if image is None:
            self.image.clear_image()
        elif isinstance(image, np.ndarray):
            self.image.setSourcePixmap(pixmap_from_array(image))
        elif isinstance(image, QPixmap):
            self.image.setSourcePixmap(image)
        else:
            self.image.clear_image()


class BaseDefectDialog(QDialog):
    """Базовый диалог настройки детектора."""

    def __init__(
        self,
        title: str,
        source_bgr: np.ndarray | None,
        contour,
        contour_result=None,
        contour_provider=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setObjectName("DefectDialog")
        self.resize(em(110), em(52))

        self.source_bgr = source_bgr.copy() if source_bgr is not None else None
        self.contour = contour
        self.contour_result = contour_result
        self._contour_provider = contour_provider
        self._last_dir = str(ASSETS_DIR)
        self.accepted_settings = None

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(em(0.8), em(0.8), em(0.8), em(0.8))
        self.root.setSpacing(em(0.5))

        self.content = QVBoxLayout()
        self.content.setContentsMargins(0, 0, 0, 0)
        self.content.setSpacing(em(0.4))
        self.root.addLayout(self.content, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(em(0.4))
        self.load_folder_btn = button("Загрузить из папки")
        self.load_folder_btn.clicked.connect(self._load_from_folder)
        btn_row.addWidget(self.load_folder_btn)

        self.load_camera_btn = button("Загрузить с камеры", "secondary")
        self.load_camera_btn.clicked.connect(self._load_from_camera)
        btn_row.addWidget(self.load_camera_btn)

        btn_row.addStretch(1)

        self.ok_btn = button("ОК")
        self.ok_btn.clicked.connect(self._on_ok)
        btn_row.addWidget(self.ok_btn)

        self.cancel_btn = button("Отмена", "secondary")
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)
        self.root.addLayout(btn_row)

    def _load_from_folder(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выбрать изображение",
            self._last_dir,
            "Изображения (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Все файлы (*)",
        )
        if not path:
            return
        image = read_image(path)
        if image is None:
            QMessageBox.warning(self, "Загрузка изображения", "Не удалось загрузить изображение.")
            return
        self.source_bgr = image
        self._last_dir = str(Path(path).parent)
        self.on_image_changed()

    def _load_from_camera(self) -> None:
        QMessageBox.information(self, "Загрузка с камеры", "Загрузка с камеры пока не подключена.")

    def on_image_changed(self) -> None:
        if self._contour_provider is not None and self.source_bgr is not None:
            try:
                result = self._contour_provider(self.source_bgr)
                self.contour_result = result
                self.contour = result.contour if result is not None else None
            except Exception:
                self.contour_result = None
                self.contour = None
        self.run_pipeline()

    def set_context(self, source_bgr, contour, contour_result=None) -> None:
        self.source_bgr = source_bgr.copy() if source_bgr is not None else None
        self.contour = contour
        self.contour_result = contour_result

    def run_pipeline(self) -> None:
        raise NotImplementedError

    def collect_settings(self):
        raise NotImplementedError

    def apply_settings(self, settings) -> None:
        raise NotImplementedError

    def _on_ok(self) -> None:
        self.accepted_settings = self.collect_settings()
        self.accept()

"""Общее для окон настройки детекторов."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Enums import DefectStatus

from ...assets import ASSETS_DIR, AspectImage, pixmap_from_array
from ...theme import BORDER, MUTED, NG_COLOR, OK_COLOR, em
from ...widgets import WheelSafeComboBox, button, caption

ADAPTIVE_THRESHOLD_TYPES = [
    ("MEAN_C", cv2.ADAPTIVE_THRESH_MEAN_C),
    ("GAUSSIAN_C", cv2.ADAPTIVE_THRESH_GAUSSIAN_C),
]
THRESHOLD_TYPES = [
    ("BINARY", cv2.THRESH_BINARY),
    ("BINARY_INV", cv2.THRESH_BINARY_INV),
]
MORPH_TYPES = [
    ("ERODE", cv2.MORPH_ERODE),
    ("DILATE", cv2.MORPH_DILATE),
    ("OPEN", cv2.MORPH_OPEN),
    ("CLOSE", cv2.MORPH_CLOSE),
    ("GRADIENT", cv2.MORPH_GRADIENT),
    ("TOPHAT", cv2.MORPH_TOPHAT),
    ("BLACKHAT", cv2.MORPH_BLACKHAT),
]
MORPH_SHAPES = [
    ("RECT", cv2.MORPH_RECT),
    ("CROSS", cv2.MORPH_CROSS),
    ("ELLIPSE", cv2.MORPH_ELLIPSE),
]

# Единые высоты строк таблиц параметров во всех блоках окна.
PARAM_TITLE_EM = 2.3
PARAM_HEADER_EM = 1.7
PARAM_ROW_EM = 2.1


def enum_combo(options: list[tuple[str, int]], value: int | None = None) -> QComboBox:
    box = WheelSafeComboBox()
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


_STATUS_COLORS = {
    DefectStatus.NONE: MUTED,
    DefectStatus.OK: OK_COLOR,
    DefectStatus.NG: NG_COLOR,
}


def status_label() -> QLabel:
    lbl = QLabel(DefectStatus.NONE.text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"color: {MUTED}; font-size: 12pt; font-weight: 700;")
    lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    lbl.setFixedHeight(em(1.8))
    return lbl


def set_status(lbl: QLabel, status: DefectStatus) -> None:
    lbl.setText(status.text)
    color = _STATUS_COLORS.get(status, MUTED)
    lbl.setStyleSheet(f"color: {color}; font-size: 12pt; font-weight: 700;")


def read_image(path: str | Path) -> np.ndarray | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def param_table(rows: list[tuple[str, QWidget]]) -> QTableWidget:
    """Таблица параметров: только реальные строки, без чередования цветов."""
    table = QTableWidget(len(rows), 2)
    table.setObjectName("ParamTable")
    table.setHorizontalHeaderLabels(["Тип операции", "Значение операции"])
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(False)
    table.setShowGrid(True)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    table.setWordWrap(True)
    table.setMinimumWidth(0)
    table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    header = table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    header.setHighlightSections(False)
    header.setMinimumSectionSize(em(2))

    vertical = table.verticalHeader()
    vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    vertical.setDefaultSectionSize(em(PARAM_ROW_EM))
    vertical.setMinimumSectionSize(em(PARAM_ROW_EM))

    for index, (label, widget) in enumerate(rows):
        name_item = QTableWidgetItem(label)
        name_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        table.setItem(index, 0, name_item)

        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(em(0.15), 0, em(0.15), 0)
        layout.setSpacing(0)
        widget.setMinimumWidth(0)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(widget)
        table.setCellWidget(index, 1, holder)
        table.setRowHeight(index, em(PARAM_ROW_EM))

    table.setStyleSheet(
        f"QTableWidget#ParamTable {{"
        f" background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 0px;"
        f" gridline-color: {BORDER}; font-size: 8.5pt;"
        f"}}"
        f"QTableWidget#ParamTable::item {{"
        f" background: #FFFFFF; padding: 1px 4px;"
        f"}}"
        f"QTableWidget#ParamTable QHeaderView::section {{"
        f" background: #F1F3F7; border: none;"
        f" border-right: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};"
        f" padding: 2px 4px; font-weight: 600;"
        f"}}"
    )

    header_height = max(table.horizontalHeader().sizeHint().height(), em(PARAM_HEADER_EM))
    table.setFixedHeight(header_height + em(PARAM_ROW_EM) * len(rows) + 2)
    return table


class StageTile(QFrame):
    """Блок этапа: одинаковые по размеру картинки и области параметров."""

    def __init__(
        self,
        title: str,
        params: list[tuple[str, QWidget]] | None = None,
        param_rows: int = 0,
        bottom_widget: QWidget | None = None,
        image_height_em: float = 12.0,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StageCard")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.3), em(0.25), em(0.3), em(0.25))
        layout.setSpacing(em(0.2))

        self.title = caption(title)
        self.title.setFixedHeight(em(PARAM_TITLE_EM))
        self.title.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.title)

        self.image = AspectImage()
        self.image.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.image.setFixedHeight(em(image_height_em))
        layout.addWidget(self.image)

        reserved_rows = max(param_rows, len(params) if params else 0)
        self.params_area = QWidget()
        self.params_area.setFixedHeight(
            em(PARAM_HEADER_EM) + em(PARAM_ROW_EM) * reserved_rows + 2
        )
        area_layout = QVBoxLayout(self.params_area)
        area_layout.setContentsMargins(0, 0, 0, 0)
        area_layout.setSpacing(0)

        if params:
            area_layout.addWidget(param_table(params))
            area_layout.addStretch(1)
        if bottom_widget is not None:
            bottom_widget.setParent(self.params_area)
            if not params:
                area_layout.addStretch(1)
                area_layout.addWidget(bottom_widget)
                area_layout.addStretch(1)
            else:
                area_layout.addWidget(bottom_widget)
        layout.addWidget(self.params_area)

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
        camera_manager=None,
        camera_type=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setObjectName("DefectDialog")
        self.resize(em(90), em(32))

        self.source_bgr = source_bgr.copy() if source_bgr is not None else None
        self.contour = contour
        self.contour_result = contour_result
        self._contour_provider = contour_provider
        self._camera_manager = camera_manager
        self._camera_type = camera_type
        self._camera_request = False
        self._last_dir = str(ASSETS_DIR)
        self.accepted_settings = None
        if camera_manager is not None:
            camera_manager.frameGrabbed.connect(self._on_camera_frame)

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(em(0.8), em(0.8), em(0.8), em(0.8))
        self.root.setSpacing(em(0.5))

        self.content = QVBoxLayout()
        self.content.setContentsMargins(0, 0, 0, 0)
        self.content.setSpacing(em(0.3))
        self.root.addLayout(self.content, 0)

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
        if self._camera_manager is None or self._camera_type is None:
            QMessageBox.warning(
                self,
                "Загрузка с камеры",
                "Камера не выбрана или управление камерами недоступно.",
            )
            return
        self._camera_request = True
        self.load_camera_btn.setEnabled(False)
        self.load_camera_btn.setText("Загрузка…")
        self._camera_manager.grab_frame(self._camera_type)

    def _on_camera_frame(self, camera, image, message: str) -> None:
        if not self._camera_request or camera != self._camera_type:
            return
        self._camera_request = False
        self.load_camera_btn.setEnabled(True)
        self.load_camera_btn.setText("Загрузить с камеры")

        if image is None:
            QMessageBox.warning(
                self,
                "Загрузка с камеры",
                message or "Не удалось получить кадр с камеры.",
            )
            return

        self.source_bgr = image
        self.on_image_changed()

    def done(self, result: int) -> None:
        if self._camera_manager is not None:
            try:
                self._camera_manager.frameGrabbed.disconnect(
                    self._on_camera_frame
                )
            except (RuntimeError, TypeError):
                pass
        self._camera_request = False
        super().done(result)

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

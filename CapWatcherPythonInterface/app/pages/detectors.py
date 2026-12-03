"""Вкладка «Детекторы»: конвейер обработки и тестирование детекторов."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ImageProcessing.ContourProcessor import CapContourUtils
from ImageProcessing.DefectProcessor import (
    CapInclusionDefectUtils,
    CapObloyDefectUtils,
    CapOvalityDefectUtils,
    CapPaintDefectUtils,
    CapUnderfillDefectUtils,
)
from Settings import (
    CAMERA_TYPES,
    DETECTOR_SETTINGS_KIND,
    CameraType,
    DetectorSettings,
    DetectorSettingsRepository,
    SettingsSaveFlow,
)

from ..assets import ASSETS_DIR, AspectImage, load_pixmap, pixmap_from_array
from ..theme import MUTED, NG_COLOR, OK_COLOR, em
from ..widgets import PageTopBar, SectionPanel, StageCard, button, caption, checkbox, combo, dspin, spin


class DefectStatus(Enum):
    NONE = ("NONE", MUTED)
    OK = ("OK", OK_COLOR)
    NG = ("NG", NG_COLOR)

    def __init__(self, label: str, color: str) -> None:
        self.label = label
        self.color = color


DEFECTS = ["Овальность", "Вкрапления", "Непрокрас", "Облой", "Недолив"]


@dataclass
class Stage:
    title: str
    params: list[tuple[str | None, QWidget]] = field(default_factory=list)
    result: bool = False
    image: str | None = None


# ---------------------------------------------------------------------------
# BindEnums-подобные словари для OpenCV enum'ов
# ---------------------------------------------------------------------------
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


class StageStrip(QScrollArea):
    """Одна строка карточек этапов с горизонтальной прокруткой."""

    def __init__(self, cards: list[StageCard], parent=None) -> None:
        super().__init__(parent)
        self._cards = cards
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("PipelineContent")
        layout = QHBoxLayout(content)
        layout.setContentsMargins(em(0.2), em(0.2), em(0.2), em(0.2))
        layout.setSpacing(em(0.45))
        for card in cards:
            layout.addWidget(card, 0)
        layout.addStretch(1)
        self.setWidget(content)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_sizes()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_sizes()

    def _sync_sizes(self) -> None:
        if not self._cards:
            return
        panel_width = self.viewport().width()
        panel_height = self.viewport().height()
        if panel_width <= 1 or panel_height <= 1:
            return
        content = self.widget()
        if content is None or content.layout() is None:
            return
        layout = content.layout()
        content_margins = layout.contentsMargins()
        card_layout = self._cards[0].layout()
        card_margins = card_layout.contentsMargins()
        spacing = layout.spacing()
        cards_count = len(self._cards)

        min_card_width = em(15)
        image_width = max(1, round(panel_width * 2 / 3))
        card_width = max(min_card_width, image_width + card_margins.left() + card_margins.right())
        image_height = max(1, round(panel_height * 2 / 3))
        card_height = max(1, panel_height - content_margins.top() - content_margins.bottom())

        for card in self._cards:
            card.setFixedSize(card_width, card_height)
            card.set_image_size(image_width, image_height)

        total_width = (
            content_margins.left()
            + content_margins.right()
            + cards_count * card_width
            + (cards_count - 1) * spacing
        )
        content.setMinimumWidth(total_width)

class DetectorsPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        self._home = None
        self._ready = False
        self._suspend = False
        self._last_dir = str(ASSETS_DIR)
        self.source_bgr = self._read_image(ASSETS_DIR / "bottom.jpg")
        self.detectors_repo = DetectorSettingsRepository()
        self.detectors_repo.ensure()
        self._save_flow = SettingsSaveFlow(DETECTOR_SETTINGS_KIND)

        self._result_labels: list[QLabel] = []
        self._result_statuses: list[DefectStatus] = [DefectStatus.NONE] * len(DEFECTS)
        self._stage_cards_by_defect: list[list[StageCard]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        top = PageTopBar("Настройка детекторов дефектов по камерам")
        top.controls.addWidget(QLabel("Камера:"))

        self.camera_combo = QComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(11))
        self.camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        top.controls.addWidget(self.camera_combo)

        top.controls.addWidget(QLabel("Настройки детектора:"))
        self.detector_combo = QComboBox()
        self.detector_combo.setObjectName("WhiteCombo")
        self.detector_combo.setMinimumWidth(em(11))
        self.detector_combo.currentIndexChanged.connect(self._on_detector_changed)
        top.controls.addWidget(self.detector_combo)

        top.controls.addWidget(QLabel("Название:"))
        self.name_edit = QLineEdit("Стандартные настройки")
        self.name_edit.setMinimumWidth(em(16))
        self.name_edit.setMaximumWidth(em(30))
        top.controls.addWidget(self.name_edit)

        save_button = button("Сохранить")
        save_button.clicked.connect(self._save_detector_settings)
        top.controls.addWidget(save_button)

        open_button = button("Открыть", "secondary")
        open_button.clicked.connect(self._open_settings_folder)
        top.controls.addWidget(open_button)
        top.controls.addStretch(1)

        top.controls.addWidget(QLabel("Текущий рецепт:"))
        self.current_recipe_edit = QLineEdit()
        self.current_recipe_edit.setReadOnly(True)
        self.current_recipe_edit.setPlaceholderText("Не выбран")
        self.current_recipe_edit.setMinimumWidth(em(14))
        self.current_recipe_edit.setMaximumWidth(em(22))
        top.controls.addWidget(self.current_recipe_edit)

        root.addWidget(top)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))

        content.addWidget(self._build_image_panel(), 25)
        content.addWidget(self._build_test_panel(), 50)
        content.addWidget(self._build_result_panel(), 25)
        root.addLayout(content, 1)

        self._ready = True
        self._refresh_detector_combo()
        self._sync_current_recipe()
        self.recompute_all()

    def set_home(self, home) -> None:
        self._home = home
        if hasattr(home, "assignments"):
            try:
                home.assignments.selectionChanged.connect(self._on_home_selection_changed)
            except Exception:
                pass
        self._sync_current_recipe()

    def _open_settings_folder(self) -> None:
        self.detectors_repo.ensure()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.detectors_repo.folder)))

    def _on_home_selection_changed(self) -> None:
        self._sync_current_recipe()
        self.recompute_all()

    def _sync_current_recipe(self) -> None:
        if not hasattr(self, "current_recipe_edit"):
            return
        recipe_name = ""
        if self._home is not None:
            try:
                recipe_name = self._home.get_selected_recipe_name(self._current_camera()) or ""
            except Exception:
                recipe_name = ""
        self.current_recipe_edit.setText(recipe_name)
        self.current_recipe_edit.setToolTip(recipe_name)

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else CameraType.BOTTOM_CAMERA_1

    def _on_camera_changed(self, _index: int) -> None:
        if self._suspend:
            return
        self._refresh_detector_combo()
        self._sync_current_recipe()
        self.recompute_all()

    def _on_detector_changed(self, _index: int) -> None:
        if self._suspend:
            return
        settings = self.detector_combo.currentData()
        if isinstance(settings, DetectorSettings):
            self._apply_settings(settings)
            self.recompute_all()

    def _refresh_detector_combo(self, select_name: str | None = None) -> None:
        previous = (select_name or self.detector_combo.currentText()).strip()
        settings_list = self.detectors_repo.list_for_camera(self._current_camera())
        self._suspend = True
        try:
            self.detector_combo.clear()
            selected = -1
            for index, settings in enumerate(settings_list):
                self.detector_combo.addItem(settings.name, settings)
                if settings.name == previous:
                    selected = index
            if selected < 0 and settings_list:
                selected = 0
            if selected >= 0:
                self.detector_combo.setCurrentIndex(selected)
        finally:
            self._suspend = False

        if self.detector_combo.count() > 0:
            data = self.detector_combo.currentData()
            if isinstance(data, DetectorSettings):
                self._apply_settings(data)

    def _save_detector_settings(self) -> None:
        settings = self._collect_settings()
        if not settings.name:
            QMessageBox.warning(self, self._save_flow.kind.title, "Введите название настроек детектора.")
            return
        if self.detectors_repo.exists(settings.camera_type, settings.name):
            if not self._save_flow.confirm_overwrite(self, settings.camera_type.label):
                return
        try:
            self.detectors_repo.save(settings)
        except OSError as exc:
            QMessageBox.critical(self, self._save_flow.kind.title, f"Не удалось сохранить настройки:\n{exc}")
            return
        self._save_flow.notify_saved(self)
        self._refresh_detector_combo(select_name=settings.name)
        if self._home is not None:
            self._home.refresh_assignments()

    def _build_image_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.body.addWidget(caption("Исходное изображение"))
        self.source_preview = AspectImage(self._source_pixmap())
        panel.body.addWidget(self.source_preview, 1)

        load_row = QHBoxLayout()
        load_row.setSpacing(em(0.35))
        load_folder = button("Загрузить из папки")
        load_folder.clicked.connect(self._load_from_folder)
        load_row.addWidget(load_folder, 1)
        load_row.addWidget(button("Загрузить с камеры"), 1)
        panel.body.addLayout(load_row)

        test_button = button("Протестировать", "dark")
        test_button.setMinimumHeight(em(1.9))
        test_button.clicked.connect(self.recompute_all)
        panel.body.addWidget(test_button)
        return panel

    @staticmethod
    def _read_image(path: str | Path) -> np.ndarray | None:
        try:
            data = np.fromfile(str(path), dtype=np.uint8)
        except OSError:
            return None
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)

    def _source_pixmap(self):
        pixmap = pixmap_from_array(self.source_bgr)
        return pixmap if not pixmap.isNull() else load_pixmap("bottom.jpg")

    def _load_from_folder(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выбрать изображение",
            self._last_dir,
            "Изображения (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Все файлы (*)",
        )
        if not path:
            return
        image = self._read_image(path)
        if image is None:
            QMessageBox.warning(self, "Загрузка изображения", "Не удалось загрузить изображение.")
            return
        self.source_bgr = image
        self._last_dir = str(Path(path).parent)
        self.source_preview.setSourcePixmap(pixmap_from_array(image))
        self.recompute_all()


    # ------------------------------------------------------------------
    # Центральная колонка
    # ------------------------------------------------------------------
    def _build_test_panel(self) -> SectionPanel:
        panel = SectionPanel("Тестирование детекторов")
        self.test_tabs = QTabWidget()
        self.test_tabs.setDocumentMode(True)
        self.test_tabs.setUsesScrollButtons(True)
        self.test_tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.test_tabs.currentChanged.connect(lambda _i: self._update_final_image())

        builders = [
            self._ovality_stages,
            self._inclusions_stages,
            self._inpaint_stages,
            self._obloy_stages,
            self._underfill_stages,
        ]
        self._stage_cards_by_defect = []
        for defect, builder in zip(DEFECTS, builders):
            stages = builder()
            cards = self._pipeline_page(stages)
            self.test_tabs.addTab(cards[0], defect)
            self._stage_cards_by_defect.append(cards[1])

        panel.body.addWidget(self.test_tabs)
        return panel

    def _pipeline_page(self, stages: list[Stage]):
        cards: list[StageCard] = []
        for stage in stages:
            params_widget = self._params_widget(stage)
            card = StageCard(
                stage.title,
                pixmap=load_pixmap(stage.image) if stage.image else None,
                params_widget=params_widget,
                params_scroll=True,
            )
            if stage.result:
                card._result_label = params_widget.findChild(QLabel, "ResultBig")
            cards.append(card)
        return StageStrip(cards), cards

    @staticmethod
    def _params_widget(stage: Stage) -> QWidget:
        host = QWidget()
        host.setStyleSheet("background: white;")
        host.setMinimumWidth(0)
        host.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if stage.result:
            result = QLabel("NONE")
            result.setObjectName("ResultBig")
            result.setAlignment(Qt.AlignmentFlag.AlignCenter)
            result.setMinimumWidth(0)
            result.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            layout.addWidget(result, 1)
            return host

        if not stage.params:
            layout.addStretch(1)
            return host

        rows = len(stage.params)
        table = QTableWidget(rows, 2)
        table.setObjectName("ResultsTable")
        table.setHorizontalHeaderLabels(["Тип параметра", "Значения параметра"])
        table.setMinimumWidth(0)
        table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.setAlternatingRowColors(True)
        table.setShowGrid(True)
        table.setStyleSheet(
            "QTableWidget#ResultsTable { background-color: white; alternate-background-color: white; gridline-color: #DCE3EA; }"
        )
        table.setWordWrap(True)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        header = table.horizontalHeader()
        header.setVisible(True)
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        vertical = table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        row_height = em(2.2)
        vertical.setDefaultSectionSize(row_height)

        for row, (label_text, widget) in enumerate(stage.params):
            type_item = QTableWidgetItem(label_text if label_text else "")
            type_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(row, 0, type_item)

            widget.setMinimumWidth(0)
            widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            table.setCellWidget(row, 1, widget)

        header_height = em(1.8)
        table.setFixedHeight(header_height + rows * row_height + em(0.4))
        layout.addWidget(table)
        layout.addStretch(1)
        return host

    # ------------------------------------------------------------------
    # Правая колонка
    # ------------------------------------------------------------------
    def _build_result_panel(self) -> SectionPanel:
        panel = SectionPanel("Результат поиска дефекта")
        panel.body.addWidget(caption("Финальный результат"))
        self.final_image = AspectImage()
        panel.body.addWidget(self.final_image, 3)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(0)
        title = QLabel("Обнаруженные дефекты")
        title.setObjectName("SectionTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header_row.addWidget(title)
        panel.body.addLayout(header_row)

        self.result_table = QTableWidget(len(DEFECTS), 2)
        self.result_table.setObjectName("ResultsTable")
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.result_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.result_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.result_table.setAlternatingRowColors(False)
        self.result_table.setShowGrid(False)
        self.result_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.result_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.result_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.result_table.setMinimumHeight(0)

        header = self.result_table.horizontalHeader()
        header.setVisible(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        vertical = self.result_table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical.setMinimumSectionSize(em(0.8))

        for row, defect in enumerate(DEFECTS):
            self.result_table.setItem(row, 0, QTableWidgetItem(defect))
            item = QTableWidgetItem(DefectStatus.NONE.label)
            item.setForeground(QColor(DefectStatus.NONE.color))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.result_table.setItem(row, 1, item)

        panel.body.addWidget(self.result_table, 1)
        return panel

    def _set_defect_status(self, index: int, status: DefectStatus) -> None:
        self._result_statuses[index] = status
        item = self.result_table.item(index, 1)
        if item is not None:
            item.setText(status.label)
            item.setForeground(QColor(status.color))
        # update stage "Итог" label if exists
        cards = self._stage_cards_by_defect[index] if index < len(self._stage_cards_by_defect) else []
        for card in cards:
            lbl = getattr(card, "_result_label", None)
            if lbl is not None:
                lbl.setText(status.label)
                lbl.setStyleSheet(f"color: {status.color};")

    def _set_card_image(self, defect_index: int, stage_index: int, image) -> None:
        cards = self._stage_cards_by_defect[defect_index]
        if 0 <= stage_index < len(cards):
            if image is None:
                cards[stage_index].image.clear_image()
            elif isinstance(image, np.ndarray):
                cards[stage_index].image.setSourcePixmap(pixmap_from_array(image))
            else:
                cards[stage_index].image.setSourcePixmap(image)

    def _clear_defect_images(self, defect_index: int, keep_original: bool = True) -> None:
        cards = self._stage_cards_by_defect[defect_index]
        for i, card in enumerate(cards):
            if keep_original and i == 0:
                continue
            if getattr(card, "_result_label", None) is not None:
                continue
            card.image.clear_image()


    # ------------------------------------------------------------------
    # Param binding
    # ------------------------------------------------------------------
    def _bind(self, widget: QWidget, defect_index: int) -> None:
        def handler(*_args):
            if self._ready and not self._suspend:
                self._run_defect(defect_index)

        if isinstance(widget, QComboBox):
            widget.currentIndexChanged.connect(handler)
        elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
            widget.valueChanged.connect(handler)
        elif isinstance(widget, QCheckBox):
            widget.toggled.connect(handler)

    # ------------------------------------------------------------------
    # Stage definitions
    # ------------------------------------------------------------------
    def _ovality_stages(self) -> list[Stage]:
        self.ovality_threshold = dspin(0.960, 0.0, 1.0, 3, 0.001)
        self._bind(self.ovality_threshold, 0)
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Оценка овальности", [("Коэффициент овальности:", self.ovality_threshold)]),
            Stage("Итог", result=True),
        ]

    def _inclusions_stages(self) -> list[Stage]:
        self.incl_coef_radius = dspin(0.95, 0.0, 1.0, 3, 0.01)
        self.incl_adaptive_type = enum_combo(ADAPTIVE_THRESHOLD_TYPES, cv2.ADAPTIVE_THRESH_MEAN_C)
        self.incl_threshold_type = enum_combo(THRESHOLD_TYPES, cv2.THRESH_BINARY_INV)
        self.incl_block_size = spin(21, 3, 999)
        self.incl_c = dspin(2.0, -255.0, 255.0, 2, 0.1)
        self.incl_morph_type = enum_combo(MORPH_TYPES, cv2.MORPH_OPEN)
        self.incl_morph_shape = enum_combo(MORPH_SHAPES, cv2.MORPH_ELLIPSE)
        self.incl_kernel_size = spin(3, 1, 99)
        self.incl_iterations = spin(1, 1, 99)
        self.incl_min_area = spin(10, 0, 1_000_000)
        self.incl_max_area = spin(1000, 0, 1_000_000)
        self.incl_threshold = dspin(0.5, 0.0, 1.0, 3, 0.01)

        for w in [
            self.incl_coef_radius, self.incl_adaptive_type, self.incl_threshold_type,
            self.incl_block_size, self.incl_c, self.incl_morph_type, self.incl_morph_shape,
            self.incl_kernel_size, self.incl_iterations, self.incl_min_area,
            self.incl_max_area, self.incl_threshold,
        ]:
            self._bind(w, 1)

        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Регион", [("Коэффициент от радиуса крышки:", self.incl_coef_radius)]),
            Stage("Адаптивная бинаризация", [
                ("Тип алгоритма:", self.incl_adaptive_type),
                ("Тип бинаризации:", self.incl_threshold_type),
                ("Размер окна:", self.incl_block_size),
                ("Сдвиг фильтра:", self.incl_c),
            ]),
            Stage("Морфология", [
                ("Тип морфологии:", self.incl_morph_type),
                ("Размер ядра:", self.incl_kernel_size),
                ("Тип структурирующего элемента:", self.incl_morph_shape),
                ("Количество итераций:", self.incl_iterations),
            ]),
            Stage("Ограничения размеров вкраплений", [
                ("Минимальная площадь вкрапления:", self.incl_min_area),
                ("Максимальная площадь вкрапления:", self.incl_max_area),
                ("Коэффициент округлости вкраплений:", self.incl_threshold),
            ]),
            Stage("Итог", result=True),
        ]

    def _inpaint_stages(self) -> list[Stage]:
        self.paint_s_min = dspin(0.0, 0.0, 1.0, 2, 0.01)
        self.paint_s_max = dspin(0.5, 0.0, 1.0, 2, 0.01)
        self.paint_v_min = dspin(0.3, 0.0, 1.0, 2, 0.01)
        self.paint_v_max = dspin(1.0, 0.0, 1.0, 2, 0.01)
        self.paint_min_area = spin(10, 0, 1_000_000)
        self.paint_white_threshold = spin(200, 0, 255)

        for w in [
            self.paint_s_min, self.paint_s_max, self.paint_v_min, self.paint_v_max,
            self.paint_min_area, self.paint_white_threshold,
        ]:
            self._bind(w, 2)

        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Ограничение значений каналов", [
                ("Мин. коэф. S-канала:", self.paint_s_min),
                ("Макс. коэф. S-канала:", self.paint_s_max),
                ("Мин. коэф. V-канала:", self.paint_v_min),
                ("Макс. коэф. V-канала:", self.paint_v_max),
            ]),
            Stage("Маска непрокраса"),
            Stage("Ограничения характеристик непрокраса", [
                ("Минимальная площадь непрокраса:", self.paint_min_area),
                ("Близость к белому (от 1 до 255):", self.paint_white_threshold),
            ]),
            Stage("Итог", result=True),
        ]

    def _obloy_stages(self) -> list[Stage]:
        self.obloy_offset = dspin(5.0, 0.0, 999.0, 2, 0.1)
        self.obloy_noise_area = dspin(10.0, 0.0, 1_000_000.0, 2, 1.0)
        self.obloy_morph_type = enum_combo(MORPH_TYPES, cv2.MORPH_OPEN)
        self.obloy_kernel = spin(3, 1, 99)
        self.obloy_morph_shape = enum_combo(MORPH_SHAPES, cv2.MORPH_ELLIPSE)
        self.obloy_iterations = spin(1, 1, 99)
        self.obloy_min_area = dspin(10.0, 0.0, 1_000_000.0, 2, 1.0)

        for w in [
            self.obloy_offset, self.obloy_noise_area, self.obloy_morph_type,
            self.obloy_kernel, self.obloy_morph_shape, self.obloy_iterations, self.obloy_min_area,
        ]:
            self._bind(w, 3)

        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Определение зоны анализа", [("Смещение от контура крышки:", self.obloy_offset)]),
            Stage("Маска крышки"),
            Stage("Предполагаемый облой"),
            Stage("Фильтрация шума в зоне поиска", [("Площадь шума:", self.obloy_noise_area)]),
            Stage("Морфология", [
                ("Тип морфологии:", self.obloy_morph_type),
                ("Размер ядра:", self.obloy_kernel),
                ("Тип структурирующего элемента:", self.obloy_morph_shape),
                ("Количество итераций:", self.obloy_iterations),
            ]),
            Stage("Ограничения размеров облоя", [("Минимальный размер облоя:", self.obloy_min_area)]),
            Stage("Итог", result=True),
        ]

    def _underfill_stages(self) -> list[Stage]:
        self.uf_caps_color = spin(128, 0, 255)
        self.uf_decolorize = checkbox("", False)
        self.uf_normalize = checkbox("", False)
        self.uf_preserve = checkbox("", False)
        self.uf_coef_radius = dspin(0.8, 0.0, 1.0, 2, 0.01)
        self.uf_inner_offset = spin(5, 0, 999)
        self.uf_rect_height = dspin(0.5, 0.0, 1.0, 2, 0.01)
        self.uf_rect_width = spin(100, 1, 9999)
        self.uf_corrugations = spin(48, 0, 999)

        for w in [
            self.uf_caps_color, self.uf_decolorize, self.uf_normalize, self.uf_preserve,
            self.uf_coef_radius, self.uf_inner_offset, self.uf_rect_height,
            self.uf_rect_width, self.uf_corrugations,
        ]:
            self._bind(w, 4)

        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Цветокоррекция крышки", [
                ("Цветокорр. крышки:", self.uf_caps_color),
                ("Обесцветить фон:", self.uf_decolorize),
                ("Норм. яркость:", self.uf_normalize),
                ("Сохр. деталей:", self.uf_preserve),
            ]),
            Stage("Обрезка коронки", [("Часть радиуса для обрезки коронки:", self.uf_coef_radius)]),
            Stage("Маска кольца", [
                ("Внутренний отступ:", self.uf_inner_offset),
                ("Коэффициент высоты коронки:", self.uf_rect_height),
            ]),
            Stage("Разворот коронки", [("Ширина вырезанной коронки:", self.uf_rect_width)]),
            Stage("Сигнал (FFT)", [("Количество зубцов на коронке:", self.uf_corrugations)]),
            Stage("Итог", result=True),
        ]


    # ------------------------------------------------------------------
    # Settings collect/apply
    # ------------------------------------------------------------------
    def _collect_settings(self) -> DetectorSettings:
        return DetectorSettings(
            name=self.name_edit.text().strip(),
            camera_type=self._current_camera(),
            ovality=self._collect_ovality(),
            inclusion=self._collect_inclusion(),
            paint=self._collect_paint(),
            obloy=self._collect_obloy(),
            underfill=self._collect_underfill(),
        )

    def _collect_ovality(self):
        from ImageProcessing.DefectProcessor import OvalityDefectSettings
        return OvalityDefectSettings(ovality_threshold=float(self.ovality_threshold.value()))

    def _collect_inclusion(self):
        from ImageProcessing.DefectProcessor import InclusionDefectSettings
        return InclusionDefectSettings(
            coef_cap_radius_inclusion=float(self.incl_coef_radius.value()),
            adaptive_type=combo_value(self.incl_adaptive_type, cv2.ADAPTIVE_THRESH_MEAN_C),
            threshold_type=combo_value(self.incl_threshold_type, cv2.THRESH_BINARY_INV),
            block_size=int(self.incl_block_size.value()),
            c=float(self.incl_c.value()),
            morph_shape=combo_value(self.incl_morph_shape, cv2.MORPH_ELLIPSE),
            morph_type=combo_value(self.incl_morph_type, cv2.MORPH_OPEN),
            kernel_size=int(self.incl_kernel_size.value()),
            morph_iterations=int(self.incl_iterations.value()),
            min_area_inclusion=float(self.incl_min_area.value()),
            max_area_inclusion=float(self.incl_max_area.value()),
            inclusion_threshold=float(self.incl_threshold.value()),
        )

    def _collect_paint(self):
        from ImageProcessing.DefectProcessor import PaintDefectSettings
        return PaintDefectSettings(
            min_area_inpaint_defect=float(self.paint_min_area.value()),
            min_inpaint_white_threshold=float(self.paint_white_threshold.value()),
            s_min=float(self.paint_s_min.value()),
            s_max=float(self.paint_s_max.value()),
            v_min=float(self.paint_v_min.value()),
            v_max=float(self.paint_v_max.value()),
        )

    def _collect_obloy(self):
        from ImageProcessing.DefectProcessor import ObloyDefectSettings
        return ObloyDefectSettings(
            cap_flash_offset=float(self.obloy_offset.value()),
            noise_contour_area=float(self.obloy_noise_area.value()),
            morph_shape=combo_value(self.obloy_morph_shape, cv2.MORPH_ELLIPSE),
            morph_type=combo_value(self.obloy_morph_type, cv2.MORPH_OPEN),
            kernel_size=int(self.obloy_kernel.value()),
            morph_iterations=int(self.obloy_iterations.value()),
            min_area_obloy=float(self.obloy_min_area.value()),
        )

    def _collect_underfill(self):
        from ImageProcessing.DefectProcessor import UnderfillDefectSettings
        return UnderfillDefectSettings(
            caps_color=int(self.uf_caps_color.value()),
            decolorize_background=bool(self.uf_decolorize.isChecked()),
            normalize_brightness=bool(self.uf_normalize.isChecked()),
            preserve_details=bool(self.uf_preserve.isChecked()),
            coef_cap_radius_under_fill=float(self.uf_coef_radius.value()),
            rect_height_coef=float(self.uf_rect_height.value()),
            inner_offset=int(self.uf_inner_offset.value()),
            underfill_rect_width=int(self.uf_rect_width.value()),
            corrugations_count_for_under_fill=float(self.uf_corrugations.value()),
        )

    def _apply_settings(self, settings: DetectorSettings) -> None:
        self._suspend = True
        try:
            self.name_edit.setText(settings.name)

            self.ovality_threshold.setValue(settings.ovality.ovality_threshold)

            self.incl_coef_radius.setValue(settings.inclusion.coef_cap_radius_inclusion)
            self._set_combo_data(self.incl_adaptive_type, settings.inclusion.adaptive_type)
            self._set_combo_data(self.incl_threshold_type, settings.inclusion.threshold_type)
            self.incl_block_size.setValue(settings.inclusion.block_size)
            self.incl_c.setValue(settings.inclusion.c)
            self._set_combo_data(self.incl_morph_type, settings.inclusion.morph_type)
            self._set_combo_data(self.incl_morph_shape, settings.inclusion.morph_shape)
            self.incl_kernel_size.setValue(settings.inclusion.kernel_size)
            self.incl_iterations.setValue(settings.inclusion.morph_iterations)
            self.incl_min_area.setValue(int(settings.inclusion.min_area_inclusion))
            self.incl_max_area.setValue(int(settings.inclusion.max_area_inclusion))
            self.incl_threshold.setValue(settings.inclusion.inclusion_threshold)

            self.paint_s_min.setValue(settings.paint.s_min)
            self.paint_s_max.setValue(settings.paint.s_max)
            self.paint_v_min.setValue(settings.paint.v_min)
            self.paint_v_max.setValue(settings.paint.v_max)
            self.paint_min_area.setValue(int(settings.paint.min_area_inpaint_defect))
            self.paint_white_threshold.setValue(int(settings.paint.min_inpaint_white_threshold))

            self.obloy_offset.setValue(settings.obloy.cap_flash_offset)
            self.obloy_noise_area.setValue(settings.obloy.noise_contour_area)
            self._set_combo_data(self.obloy_morph_type, settings.obloy.morph_type)
            self.obloy_kernel.setValue(settings.obloy.kernel_size)
            self._set_combo_data(self.obloy_morph_shape, settings.obloy.morph_shape)
            self.obloy_iterations.setValue(settings.obloy.morph_iterations)
            self.obloy_min_area.setValue(settings.obloy.min_area_obloy)

            self.uf_caps_color.setValue(settings.underfill.caps_color)
            self.uf_decolorize.setChecked(settings.underfill.decolorize_background)
            self.uf_normalize.setChecked(settings.underfill.normalize_brightness)
            self.uf_preserve.setChecked(settings.underfill.preserve_details)
            self.uf_coef_radius.setValue(settings.underfill.coef_cap_radius_under_fill)
            self.uf_inner_offset.setValue(settings.underfill.inner_offset)
            self.uf_rect_height.setValue(settings.underfill.rect_height_coef)
            self.uf_rect_width.setValue(settings.underfill.underfill_rect_width)
            self.uf_corrugations.setValue(int(settings.underfill.corrugations_count_for_under_fill))
        finally:
            self._suspend = False

    @staticmethod
    def _set_combo_data(box: QComboBox, value: int) -> None:
        idx = box.findData(value)
        if idx >= 0:
            box.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------
    def recompute_all(self) -> None:
        if not self._ready:
            return
        self._sync_current_recipe()
        if self.source_bgr is None:
            for i in range(len(DEFECTS)):
                self._set_defect_status(i, DefectStatus.NONE)
                self._clear_defect_images(i)
            self.final_image.clear_image()
            return

        self.source_preview.setSourcePixmap(self._source_pixmap())
        for i in range(len(DEFECTS)):
            self._set_card_image(i, 0, pixmap_from_array(self.source_bgr))
            self._run_defect(i)

    def _get_contour_result(self):
        if self.source_bgr is None or self._home is None:
            return None
        camera = self._current_camera()
        recipe = self._home.get_selected_recipe(camera)
        if recipe is None:
            return None
        try:
            params = recipe.to_cap_params()
            return CapContourUtils(params).get_cap_contour(self.source_bgr)
        except Exception:
            return None

    def _run_defect(self, defect_index: int) -> None:
        if not self._ready or self._suspend:
            return
        self._set_card_image(defect_index, 0, pixmap_from_array(self.source_bgr) if self.source_bgr is not None else None)

        contour_result = self._get_contour_result()
        contour = contour_result.contour if contour_result is not None else None

        try:
            if defect_index == 0:
                self._run_ovality(contour)
            elif defect_index == 1:
                self._run_inclusion(contour)
            elif defect_index == 2:
                self._run_paint(contour)
            elif defect_index == 3:
                self._run_obloy(contour, contour_result)
            elif defect_index == 4:
                self._run_underfill(contour)
        except Exception:
            self._set_defect_status(defect_index, DefectStatus.NONE)
            self._clear_defect_images(defect_index)
        self._update_final_image()

    def _update_final_image(self) -> None:
        # Show final result of currently selected defect tab, if available
        if not hasattr(self, "final_image"):
            return
        idx = self.test_tabs.currentIndex() if hasattr(self, "test_tabs") else 0
        if 0 <= idx < len(self._stage_cards_by_defect):
            cards = self._stage_cards_by_defect[idx]
            # last non-result card with image, or the one before Итог
            for card in reversed(cards):
                if getattr(card, "_result_label", None) is not None:
                    continue
                pix = card.image.pixmap()
                if pix is not None and not pix.isNull():
                    self.final_image.setSourcePixmap(pix)
                    return
        self.final_image.clear_image()


    def _run_ovality(self, contour) -> None:
        idx = 0
        if self.source_bgr is None or contour is None or len(contour) < 5:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return
        utils = CapOvalityDefectUtils(self._collect_ovality())
        draw = self.source_bgr.copy()
        is_oval = utils.check_ovality(None, self.source_bgr, draw, None, contour)
        self._set_card_image(idx, 1, draw)
        self._set_defect_status(idx, DefectStatus.NG if is_oval else DefectStatus.OK)

    def _run_inclusion(self, contour) -> None:
        idx = 1
        if self.source_bgr is None or contour is None or len(contour) < 5:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return
        utils = CapInclusionDefectUtils(self._collect_inclusion())
        draw = self.source_bgr.copy()
        gray = cv2.cvtColor(self.source_bgr, cv2.COLOR_BGR2GRAY)

        # Stage 1: search area
        area_view = self.source_bgr.copy()
        utils.draw_search_area(area_view, contour)
        self._set_card_image(idx, 1, area_view)

        # Stage 2: adaptive binarization
        binary = utils.adaptive_binarize_step(gray, contour)
        self._set_card_image(idx, 2, binary)

        # Stage 3: morphology
        morph = utils.morphology_step(binary)
        self._set_card_image(idx, 3, morph)

        # Stage 4: detection contours
        contour_view = self.source_bgr.copy()
        is_defect = utils.detect_inclusions_step(morph, contour_view, None)
        self._set_card_image(idx, 4, contour_view)

        self._set_defect_status(idx, DefectStatus.NG if is_defect else DefectStatus.OK)

    def _run_paint(self, contour) -> None:
        idx = 2
        if self.source_bgr is None or contour is None or len(contour) < 5:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return
        utils = CapPaintDefectUtils(self._collect_paint())
        draw = self.source_bgr.copy()

        # Stage 1: white mask
        white_mask = utils.create_white_mask_step(self.source_bgr, contour)
        self._set_card_image(idx, 1, white_mask)

        # Stage 2: masked defects
        masked_defects = utils.create_masked_defects_step(white_mask, self.source_bgr, contour)
        self._set_card_image(idx, 2, masked_defects)

        # Stage 3: contours
        contours_view = self.source_bgr.copy()
        is_defect = utils.draw_paint_defect_contours_step(masked_defects, self.source_bgr, contours_view, None)
        self._set_card_image(idx, 3, contours_view)

        self._set_defect_status(idx, DefectStatus.NG if is_defect else DefectStatus.OK)

    def _run_obloy(self, contour, contour_result) -> None:
        idx = 3
        if self.source_bgr is None or contour is None or len(contour) < 5 or contour_result is None:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return
        blur2 = contour_result.blur2
        blur1 = contour_result.blur1
        if blur2 is None:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return

        utils = CapObloyDefectUtils(self._collect_obloy())
        center = utils.compute_center(contour)
        radius = utils.compute_radius(contour, center)
        if radius <= 0:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return

        cap_mask = np.zeros(self.source_bgr.shape[:2], dtype=np.uint8)
        utils.create_cap_mask(cap_mask, self.source_bgr, center, radius)

        # Stage 1: cap mask overlay
        overlay = self.source_bgr.copy()
        blue = np.zeros_like(self.source_bgr)
        blue[:] = (255, 0, 0)
        mask_bool = cap_mask > 0
        overlay[mask_bool] = cv2.addWeighted(self.source_bgr, 0.65, blue, 0.35, 0)[mask_bool]
        self._set_card_image(idx, 1, overlay)

        # Stage 2: blur input
        self._set_card_image(idx, 2, blur2)

        # Stage 3: after AND
        and_result = utils.apply_cap_mask(cap_mask, blur2)
        self._set_card_image(idx, 3, and_result)

        # Stage 4: filtered blur
        filtered_blur = utils.filter_noise(and_result)
        self._set_card_image(idx, 4, filtered_blur)

        # Stage 5: morphology
        morph = utils.apply_morphology(filtered_blur)
        self._set_card_image(idx, 5, morph)

        # Stage 6: contours / result
        valid_contours = utils.analyze(morph)
        is_defect = utils.is_obloy_exist(valid_contours)
        contour_view = self.source_bgr.copy()
        utils.draw_if_needed(is_defect, contour_view, valid_contours)
        self._set_card_image(idx, 6, contour_view)

        self._set_defect_status(idx, DefectStatus.NG if is_defect else DefectStatus.OK)

    def _run_underfill(self, contour) -> None:
        idx = 4
        if self.source_bgr is None or contour is None or len(contour) < 5:
            self._set_defect_status(idx, DefectStatus.NONE)
            self._clear_defect_images(idx)
            return
        utils = CapUnderfillDefectUtils(self._collect_underfill())

        # Stage 1: color corrected
        corrected = utils.create_corrected_image(self.source_bgr)
        self._set_card_image(idx, 1, corrected)

        corrected_gray = utils.create_gray(corrected)
        outer_ellipse, inner_ellipse = utils.create_ellipses(contour)

        # Stage 2: ellipses
        ellipse_view = self.source_bgr.copy()
        cv2.ellipse(ellipse_view, outer_ellipse, (0, 255, 0), 2)
        cv2.ellipse(ellipse_view, inner_ellipse, (0, 0, 255), 2)
        self._set_card_image(idx, 2, ellipse_view)

        # Stage 3: crown mask / masked gray
        crown_mask = utils.create_crown_mask(self.source_bgr, outer_ellipse, inner_ellipse)
        masked_gray = utils.apply_mask(corrected_gray, crown_mask)
        self._set_card_image(idx, 3, masked_gray)

        # Stage 4: stripe
        rect_height = utils.calculate_rect_height(outer_ellipse)
        stripe = utils.create_stripe(masked_gray, outer_ellipse, inner_ellipse, rect_height)
        self._set_card_image(idx, 4, stripe)

        # Stage 5: signal
        signal = utils.build_signal(stripe, rect_height)
        signal_plot = self._create_signal_plot(signal)
        self._set_card_image(idx, 5, signal_plot)

        # Result
        is_defect = utils.analyze_underfill_fft(signal)
        self._set_defect_status(idx, DefectStatus.NG if is_defect else DefectStatus.OK)

    @staticmethod
    def _create_signal_plot(signal: np.ndarray) -> np.ndarray:
        width = max(2, int(len(signal)))
        height = 300
        plot = np.zeros((height, width, 3), dtype=np.uint8)
        if signal is None or len(signal) < 2:
            return plot
        sig = np.asarray(signal, dtype=np.float32)
        s_min = float(sig.min())
        s_max = float(sig.max())
        s_range = s_max - s_min
        if s_range <= 1e-4:
            s_range = 1.0
        ys = height - 1 - ((sig - s_min) / s_range * (height - 1)).astype(np.int32)
        xs = np.arange(len(sig), dtype=np.int32)
        pts = np.stack([xs, ys], axis=1).reshape(-1, 1, 2)
        cv2.polylines(plot, [pts], False, (0, 255, 0), 1)
        return plot

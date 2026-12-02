"""Вкладка «Рецепты»: изображение, этапы обработки и финальный контур."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ImageProcessing.ContourProcessor import (
    CAP_CONTRAST_OPTIONS,
    CAP_TYPE_OPTIONS,
    CapContrast,
    CapContourUtils,
    CapRecipeParams,
    CapType,
    resolve_cap_type,
)

from ..assets import ASSETS_DIR, AspectImage, load_pixmap, pixmap_from_array
from ..theme import em
from ..widgets import (
    PageTopBar,
    SectionPanel,
    StageCard,
    button,
    caption,
    combo,
    dspin,
    muted,
    spin,
)

CAMERAS = [
    "Верхняя камера 1",
    "Верхняя камера 2",
    "Боковая камера 1",
    "Боковая камера 2",
    "Боковая камера 3",
    "Боковая камера 4",
]


class RecipesPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        self._ready = False
        self._last_dir = str(ASSETS_DIR)
        self.source_bgr = self._read_image(ASSETS_DIR / "bottom.jpg")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Верхняя панель
        # ------------------------------------------------------------------
        top = PageTopBar("Настройка рецептов по камерам")
        top.controls.addWidget(QLabel("Камера:"))
        top.controls.addWidget(combo(CAMERAS))
        top.controls.addWidget(QLabel("Рецепт:"))
        top.controls.addWidget(combo(["settings_1", "settings_2", "settings_3"]))
        top.controls.addWidget(QLabel("Название:"))
        name = QLineEdit("Крышка белая 28мм")
        top.controls.addWidget(name, 1)
        top.controls.addWidget(button("Сохранить"))
        top.controls.addWidget(button("Открыть папку", "secondary"))
        self.status_label = muted("Готов")
        top.controls.addWidget(self.status_label)
        root.addWidget(top)

        # ------------------------------------------------------------------
        # Содержимое: изображение / параметры / финальный контур
        # ------------------------------------------------------------------
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))

        image_panel = self._build_image_panel()
        params_panel = self._build_params_panel()
        result_panel = self._build_result_panel()

        # Боковые панели должны делить ширину поровну независимо от содержимого,
        # а центральная — занимать всё оставшееся место.
        for panel in (image_panel, result_panel):
            panel.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Expanding,
            )
        content.addWidget(image_panel, 1)
        content.addWidget(params_panel, 2)
        content.addWidget(result_panel, 1)

        root.addLayout(content, 1)

        self._ready = True
        self.recompute_all()

    # ------------------------------------------------------------------
    # Левая колонка
    # ------------------------------------------------------------------
    def _build_image_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.body.addWidget(caption("Исходное изображение"))

        self.source_preview = AspectImage(self._source_pixmap())
        panel.body.addWidget(self.source_preview, 1)

        load_row = QHBoxLayout()
        load_row.setSpacing(em(0.35))
        load_button = button("Загрузить из папки")
        load_button.clicked.connect(self._load_from_folder)
        load_row.addWidget(load_button, 1)
        load_row.addWidget(button("Загрузить с камеры"), 1)
        panel.body.addLayout(load_row)

        panel.body.addWidget(self._build_cap_type_panel())

        find_button = button("Найти контур крышки", "dark")
        find_button.setMinimumHeight(em(1.9))
        find_button.clicked.connect(lambda: self.recompute_all())
        panel.body.addWidget(find_button)
        return panel

    def _build_cap_type_panel(self) -> SectionPanel:
        panel = SectionPanel("Тип крышки")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(em(0.8))

        type_column = QVBoxLayout()
        type_column.setSpacing(em(0.2))
        type_column.addWidget(caption("Тип крышки"))
        self.cap_type_combo = QComboBox()
        for cap_type in CAP_TYPE_OPTIONS:
            self.cap_type_combo.addItem(cap_type.label, cap_type)
        self.cap_type_combo.currentIndexChanged.connect(self._sync_cap_type)
        type_column.addWidget(self.cap_type_combo)
        row.addLayout(type_column, 1)

        contrast_column = QVBoxLayout()
        contrast_column.setSpacing(em(0.2))
        contrast_column.addWidget(caption("Контрастность"))
        self.cap_contrast_combo = QComboBox()
        for contrast in CAP_CONTRAST_OPTIONS:
            self.cap_contrast_combo.addItem(contrast.label, contrast)
        self.cap_contrast_combo.currentIndexChanged.connect(self._sync_cap_type)
        contrast_column.addWidget(self.cap_contrast_combo)
        row.addLayout(contrast_column, 1)

        panel.body.addLayout(row)
        self._sync_cap_type()
        return panel

    def _sync_cap_type(self, _value: int | None = None) -> None:
        cap_type = self._current_cap_type()
        contrast_enabled = cap_type is CapType.COLORED
        self.cap_contrast_combo.setEnabled(contrast_enabled)
        self.cap_contrast_combo.setToolTip(
            ""
            if contrast_enabled
            else "Доступно только для типа «Цветная»"
        )
        if not contrast_enabled:
            self.cap_contrast_combo.blockSignals(True)
            self.cap_contrast_combo.setCurrentIndex(0)
            self.cap_contrast_combo.blockSignals(False)

        if hasattr(self, "recipe_tabs"):
            if cap_type is CapType.BLACK_OR_BROWN:
                self.recipe_tabs.setCurrentIndex(1)
            elif cap_type in (CapType.WHITE, CapType.COLORED):
                self.recipe_tabs.setCurrentIndex(0)

        if self._ready:
            self.recompute_all()

    def _current_cap_type(self) -> CapType:
        value = self.cap_type_combo.currentData()
        return value if isinstance(value, CapType) else CapType.NOT_SELECTED

    def _current_contrast(self) -> CapContrast:
        value = self.cap_contrast_combo.currentData()
        return value if isinstance(value, CapContrast) else CapContrast.NOT_SPECIFIED

    # ------------------------------------------------------------------
    # Центральная колонка
    # ------------------------------------------------------------------
    def _build_params_panel(self) -> SectionPanel:
        panel = SectionPanel("Параметры рецепта — этапы обработки")
        self.recipe_tabs = QTabWidget()
        self.recipe_tabs.setDocumentMode(True)
        self.recipe_tabs.setUsesScrollButtons(True)
        self.recipe_tabs.addTab(self._color_stage_grid(), "Бесцветная / цветная крышка")
        self.recipe_tabs.addTab(self._black_stage_grid(), "Чёрная крышка")
        panel.body.addWidget(self.recipe_tabs)
        return panel

    def _color_stage_grid(self) -> QWidget:
        self.color_saturation = spin(128, 0, 255)
        self.color_caps_color = spin(128, 0, 255)
        self.color_window = combo(["3", "5", "7", "9", "11", "13", "15"])
        self.color_morph = combo(["1", "2", "3"])
        self.color_contour_correction = dspin(1.15, 0.0, 10.0, 2, 0.01)

        self.color_stage_cards = {
            "original": StageCard(
                "Оригинал",
                pixmap=self._source_pixmap(),
                param_rows=1,
            ),
            "saturation": StageCard(
                "Сатурация",
                params=[(None, self.color_saturation)],
                param_rows=1,
            ),
            "caps_color": StageCard(
                "Цв. коррекция",
                params=[(None, self.color_caps_color)],
                param_rows=1,
            ),
            "window": StageCard(
                "Оконный фильтр",
                params=[(None, self.color_window)],
                param_rows=1,
            ),
            "morphology": StageCard(
                "Морф. фильтр",
                params=[(None, self.color_morph)],
                param_rows=1,
            ),
            "contour": StageCard(
                "Корр. контура",
                params=[(None, self.color_contour_correction)],
                param_rows=1,
            ),
        }
        self._connect_param(self.color_saturation)
        self._connect_param(self.color_caps_color)
        self._connect_param(self.color_window)
        self._connect_param(self.color_morph)
        self._connect_param(self.color_contour_correction)
        return self._stage_grid(list(self.color_stage_cards.values()))

    def _black_stage_grid(self) -> QWidget:
        self.black_saturation = spin(128, 0, 255)
        self.black_median = combo(["3", "5", "7", "9"])
        self.black_canny = spin(100, 0, 255)
        self.black_contour_correction = dspin(1.15, 0.0, 10.0, 2, 0.01)

        self.black_stage_cards = {
            "original": StageCard(
                "Оригинал",
                pixmap=self._source_pixmap(),
                param_rows=1,
            ),
            "saturation": StageCard(
                "Сатурация",
                params=[(None, self.black_saturation)],
                param_rows=1,
            ),
            "median": StageCard(
                "Медианный фильтр",
                params=[(None, self.black_median)],
                param_rows=1,
            ),
            "edges": StageCard(
                "Фильтр Канни",
                params=[(None, self.black_canny)],
                param_rows=1,
            ),
            "contour": StageCard(
                "Корр. контура",
                params=[(None, self.black_contour_correction)],
                param_rows=1,
            ),
        }
        self._connect_param(self.black_saturation)
        self._connect_param(self.black_median)
        self._connect_param(self.black_canny)
        self._connect_param(self.black_contour_correction)
        return self._stage_grid(list(self.black_stage_cards.values()))

    @staticmethod
    def _stage_grid(stages: list[StageCard]) -> QWidget:
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.45))
        grid.setVerticalSpacing(em(0.45))
        for index, stage in enumerate(stages):
            grid.addWidget(stage, index // 3, index % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        for row in range(2):
            grid.setRowStretch(row, 1)
        return host

    # ------------------------------------------------------------------
    # Правая колонка
    # ------------------------------------------------------------------
    def _build_result_panel(self) -> SectionPanel:
        panel = SectionPanel("Результат поиска контура")
        panel.body.addWidget(caption("Финальный контур"))
        self.result_image = AspectImage()
        panel.body.addWidget(self.result_image, 1)
        return panel

    # ------------------------------------------------------------------
    # Загрузка изображения
    # ------------------------------------------------------------------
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
            self._set_status("Не удалось открыть изображение")
            return

        self.source_bgr = image
        self._last_dir = str(Path(path).parent)
        self.source_preview.setSourcePixmap(pixmap_from_array(image))
        self.recompute_all()

    # ------------------------------------------------------------------
    # Пересчёт контура
    # ------------------------------------------------------------------
    def _connect_param(self, widget: QWidget) -> None:
        if isinstance(widget, QComboBox):
            widget.currentTextChanged.connect(self._on_params_changed)
        else:
            widget.valueChanged.connect(self._on_params_changed)

    def _on_params_changed(self, *_args) -> None:
        if self._ready:
            self.recompute_all()

    def _collect_params(self) -> CapRecipeParams:
        cap_type = resolve_cap_type(
            self._current_cap_type(),
            self._current_contrast(),
        )
        return CapRecipeParams(
            caps_color=int(self.color_caps_color.value()),
            window=int(self.color_window.currentText()),
            morph_size=int(self.color_morph.currentText()),
            saturation_color=int(self.color_saturation.value()),
            contour_correction_color=float(self.color_contour_correction.value()),
            cap_type=cap_type,
            saturation_black_or_brown=int(self.black_saturation.value()),
            median_filter=int(self.black_median.currentText()),
            canny_threshold=int(self.black_canny.value()),
            contour_correction_black_or_brown=float(
                self.black_contour_correction.value()
            ),
        )

    def recompute_all(self) -> None:
        if not self._ready or self.source_bgr is None:
            return

        source_pixmap = self._source_pixmap()
        self.source_preview.setSourcePixmap(source_pixmap)
        self.color_stage_cards["original"].image.setSourcePixmap(source_pixmap)
        self.black_stage_cards["original"].image.setSourcePixmap(source_pixmap)

        cap_type = self._current_cap_type()
        if cap_type is CapType.NOT_SELECTED:
            self._clear_stages(self.color_stage_cards)
            self._clear_stages(self.black_stage_cards)
            self.result_image.clear_image()
            self._set_status("Готов")
            return

        self._clear_inactive_stages(cap_type)
        params = self._collect_params()

        try:
            result = CapContourUtils(params).get_cap_contour(self.source_bgr)
        except Exception as exc:  # noqa: BLE001 (ошибку показываем в статусе)
            self._clear_active_stages(cap_type)
            self.result_image.clear_image()
            self._set_status(f"Ошибка обработки: {exc}")
            return

        if result is None:
            self._clear_active_stages(cap_type)
            self.result_image.clear_image()
            self._set_status("Контур не найден")
            return

        cards = (
            self.black_stage_cards
            if params.cap_type is CapType.BLACK_OR_BROWN
            else self.color_stage_cards
        )
        for key, image in result.stages.items():
            card = cards.get(key)
            if card is not None:
                card.image.setSourcePixmap(pixmap_from_array(image))

        final_image = result.stages.get("contour")
        self.result_image.setSourcePixmap(pixmap_from_array(final_image))
        self._set_status("Контур найден" if result.has_contour else "Контур не найден")

    @staticmethod
    def _clear_stages(cards: dict[str, StageCard]) -> None:
        for key, card in cards.items():
            if key != "original":
                card.image.clear_image()

    def _clear_active_stages(self, cap_type: CapType) -> None:
        cards = (
            self.black_stage_cards
            if cap_type is CapType.BLACK_OR_BROWN
            else self.color_stage_cards
        )
        self._clear_stages(cards)

    def _clear_inactive_stages(self, cap_type: CapType) -> None:
        cards = (
            self.color_stage_cards
            if cap_type is CapType.BLACK_OR_BROWN
            else self.black_stage_cards
        )
        self._clear_stages(cards)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)
        self.status_label.setToolTip(text)

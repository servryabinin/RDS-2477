"""Вкладка «Рецепты»: изображение, этапы обработки и финальный контур."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..assets import AspectImage, load_pixmap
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
        top.controls.addWidget(muted("Готов"))
        root.addWidget(top)

        # ------------------------------------------------------------------
        # Содержимое: изображение / параметры / финальный контур
        # ------------------------------------------------------------------
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))

        content.addWidget(self._build_image_panel(), 25)
        content.addWidget(self._build_params_panel(), 50)
        content.addWidget(self._build_result_panel(), 25)

        root.addLayout(content, 1)

    # ------------------------------------------------------------------
    # Левая колонка
    # ------------------------------------------------------------------
    def _build_image_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.body.addWidget(caption("Исходное изображение"))

        preview = AspectImage(load_pixmap("bottom.jpg"))
        panel.body.addWidget(preview, 1)

        load_row = QHBoxLayout()
        load_row.setSpacing(em(0.35))
        load_row.addWidget(button("Загрузить из папки"), 1)
        load_row.addWidget(button("Загрузить с камеры"), 1)
        panel.body.addLayout(load_row)

        panel.body.addWidget(self._build_cap_type_panel())

        find_button = button("Найти контур крышки", "dark")
        find_button.setMinimumHeight(em(1.9))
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
        self.cap_type_combo.addItems(
            [
                "Не выбрано",
                "Черная/цветная",
                "Бесцветная (белая, серая и т.д.)",
                "Цветная",
            ]
        )
        self.cap_type_combo.currentTextChanged.connect(self._sync_cap_type)
        type_column.addWidget(self.cap_type_combo)
        row.addLayout(type_column, 1)

        contrast_column = QVBoxLayout()
        contrast_column.setSpacing(em(0.2))
        contrast_column.addWidget(caption("Контрастность"))
        self.cap_contrast_combo = QComboBox()
        self.cap_contrast_combo.addItems(
            [
                "Не указана",
                "Слабоконтрастная (желтая, оранжевая и т.д.)",
                "Сильноконтрастная (зеленая, синяя и т.д.)",
            ]
        )
        self.cap_contrast_combo.currentTextChanged.connect(self._sync_cap_type)
        contrast_column.addWidget(self.cap_contrast_combo)
        row.addLayout(contrast_column, 1)

        panel.body.addLayout(row)
        self._sync_cap_type()
        return panel

    def _sync_cap_type(self, _value: str | None = None) -> None:
        cap_type = self.cap_type_combo.currentText()
        contrast_enabled = cap_type == "Цветная"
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

        if cap_type == "Черная/цветная":
            self.recipe_tabs.setCurrentIndex(1)
        elif cap_type in (
            "Бесцветная (белая, серая и т.д.)",
            "Цветная",
        ):
            self.recipe_tabs.setCurrentIndex(0)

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
        stages = [
            StageCard(
                "Оригинал",
                pixmap=load_pixmap("bottom.jpg"),
                param_rows=1,
            ),
            StageCard("Сатурация", params=[(None, spin(128, 0, 255))], param_rows=1),
            StageCard("Цв. коррекция", params=[(None, spin(128, 0, 255))], param_rows=1),
            StageCard(
                "Оконный фильтр",
                params=[(None, combo(["3", "5", "7", "9", "11", "13", "15"]))],
                param_rows=1,
            ),
            StageCard("Морф. фильтр", params=[(None, combo(["1", "2", "3"]))], param_rows=1),
            StageCard("Контур", params=[(None, dspin(1.15, 0.0, 10.0, 2, 0.01))], param_rows=1),
        ]
        return self._stage_grid(stages)

    def _black_stage_grid(self) -> QWidget:
        stages = [
            StageCard(
                "Оригинал",
                pixmap=load_pixmap("bottom.jpg"),
                param_rows=1,
            ),
            StageCard("Сатурация", params=[(None, spin(128, 0, 255))], param_rows=1),
            StageCard("Медианный фильтр", params=[(None, combo(["3", "5", "7", "9"]))], param_rows=1),
            StageCard("Фильтр Канни", params=[(None, spin(100, 0, 255))], param_rows=1),
            StageCard("Корр. контура", params=[(None, dspin(1.15, 0.0, 10.0, 2, 0.01))], param_rows=1),
            StageCard("Контур", param_rows=1),
        ]
        return self._stage_grid(stages)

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
        panel.body.addWidget(AspectImage(), 1)
        return panel

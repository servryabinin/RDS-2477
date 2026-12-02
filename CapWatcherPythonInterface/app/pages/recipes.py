"""Вкладка «Рецепты»: изображение, этапы обработки и финальный контур."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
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
    FlowLayout,
    PageTopBar,
    SectionPanel,
    StageCard,
    button,
    caption,
    checkbox,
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

        cap_group = QGroupBox("Тип крышки")
        cap_flow = FlowLayout(cap_group, margin=em(0.15), spacing=em(0.5))
        for text, checked in (
            ("Белая", False),
            ("Цветная", True),
            ("Зелёная", False),
            ("Жёлтая", False),
            ("Чёрная/коричневая", False),
        ):
            cap_flow.addWidget(checkbox(text, checked))
        panel.body.addWidget(cap_group)

        find_button = button("Найти контур крышки", "dark")
        find_button.setMinimumHeight(em(1.9))
        panel.body.addWidget(find_button)
        return panel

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

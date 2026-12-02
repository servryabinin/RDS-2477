"""Вкладка «Рецепты»: изображение, этапы обработки и финальный контур."""
from __future__ import annotations

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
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

        panel.body.addWidget(self._build_cap_type_panel())

        find_button = button("Найти контур крышки", "dark")
        find_button.setMinimumHeight(em(1.9))
        panel.body.addWidget(find_button)
        return panel

    def _build_cap_type_panel(self) -> SectionPanel:
        panel = SectionPanel("Тип крышки")
        flow = FlowLayout(margin=0, spacing=em(0.6))
        self.cap_flags = {
            "black_color": checkbox("Крышка черная/цветная"),
            "neutral": checkbox("Крышка бесцветная (белая, серая и т.д.)"),
            "color": checkbox("Крышка цветная"),
            "low_contrast": checkbox(
                "Крышка слабоконтрастная (желтая, оранжевая, и т.д.)"
            ),
            "high_contrast": checkbox(
                "Крышка сильноконтрастная (зеленая, синяя и т.д.)"
            ),
        }
        for key in (
            "black_color",
            "neutral",
            "color",
            "low_contrast",
            "high_contrast",
        ):
            box = self.cap_flags[key]
            box.toggled.connect(lambda checked, k=key: self._on_cap_flag_toggled(k, checked))
            flow.addWidget(box)
        panel.body.addLayout(flow)
        self._sync_cap_flags()
        return panel

    def _on_cap_flag_toggled(self, key: str, checked: bool) -> None:
        self._sync_cap_flags()
        if not checked:
            return
        if key in ("black_color",):
            self.recipe_tabs.setCurrentIndex(1)
        elif key in ("neutral", "color", "low_contrast", "high_contrast"):
            self.recipe_tabs.setCurrentIndex(0)

    def _sync_cap_flags(self) -> None:
        black = self.cap_flags["black_color"].isChecked()
        neutral = self.cap_flags["neutral"].isChecked()
        color = self.cap_flags["color"].isChecked()
        low = self.cap_flags["low_contrast"].isChecked()
        high = self.cap_flags["high_contrast"].isChecked()

        # Несовместимые/исключающие состояния приводим к согласованному виду.
        if black:
            for key in ("neutral", "color", "low_contrast", "high_contrast"):
                self._set_flag(key, False)
            neutral = color = low = high = False
        if neutral:
            for key in ("black_color", "color", "low_contrast", "high_contrast"):
                self._set_flag(key, False)
            black = color = low = high = False
        if color and (low or high):
            # Подфлаги контраста допустимы только при выбранной "Крышка цветная".
            pass
        if low:
            self._set_flag("high_contrast", False)
            high = False
        if high:
            self._set_flag("low_contrast", False)
            low = False
        if not color:
            self._set_flag("low_contrast", False)
            self._set_flag("high_contrast", False)
            low = high = False

        any_selected = black or neutral or color or low or high
        self._set_enabled("black_color", not neutral and not color and not low and not high)
        self._set_enabled("neutral", not black and not color and not low and not high)
        self._set_enabled("color", not black and not neutral)
        self._set_enabled("low_contrast", color and not high)
        self._set_enabled("high_contrast", color and not low)

        # Базовое состояние: только три верхнеуровневых флага.
        if not any_selected:
            self._set_enabled("black_color", True)
            self._set_enabled("neutral", True)
            self._set_enabled("color", True)
            self._set_enabled("low_contrast", False)
            self._set_enabled("high_contrast", False)

    def _set_flag(self, key: str, checked: bool) -> None:
        box = self.cap_flags[key]
        if box.isChecked() == checked:
            return
        blocker = QSignalBlocker(box)
        box.setChecked(checked)
        del blocker

    def _set_enabled(self, key: str, enabled: bool) -> None:
        box = self.cap_flags[key]
        if box.isEnabled() != enabled:
            box.setEnabled(enabled)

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

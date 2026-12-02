"""Вкладка «Детекторы»: конвейер обработки и тестирование детекторов."""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..assets import AspectImage, load_pixmap
from ..theme import OK_COLOR, em
from ..widgets import (
    PageTopBar,
    SectionPanel,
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

DEFECTS = ["Овальность", "Вкрапления", "Непрокрас", "Облой", "Недолив"]


@dataclass
class Stage:
    title: str
    params: list[tuple[str | None, QWidget]] = field(default_factory=list)
    result: str | None = None
    image: str | None = None


class DetectorsPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Верхняя панель
        # ------------------------------------------------------------------
        top = PageTopBar("Настройка детекторов дефектов по камерам")
        top.controls.addWidget(QLabel("Камера:"))
        top.controls.addWidget(combo(CAMERAS))
        top.controls.addWidget(QLabel("Настройки детектора:"))
        top.controls.addWidget(combo(["settings_1", "settings_2", "settings_3"]))
        top.controls.addWidget(QLabel("Название:"))
        name = QLineEdit("Стандартные настройки")
        top.controls.addWidget(name, 1)
        top.controls.addWidget(button("Сохранить"))
        top.controls.addWidget(muted("Готов"))
        root.addWidget(top)

        # ------------------------------------------------------------------
        # Содержимое
        # ------------------------------------------------------------------
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))

        content.addWidget(self._build_image_panel(), 25)
        content.addWidget(self._build_test_panel(), 50)
        content.addWidget(self._build_result_panel(), 25)
        root.addLayout(content, 1)

    # ------------------------------------------------------------------
    # Левая колонка
    # ------------------------------------------------------------------
    def _build_image_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.body.addWidget(caption("Исходное изображение"))
        panel.body.addWidget(AspectImage(load_pixmap("bottom.jpg")), 1)

        load_row = QHBoxLayout()
        load_row.setSpacing(em(0.35))
        load_row.addWidget(button("Загрузить из папки"), 1)
        load_row.addWidget(button("Загрузить с камеры"), 1)
        panel.body.addLayout(load_row)

        test_button = button("Протестировать", "dark")
        test_button.setMinimumHeight(em(1.9))
        panel.body.addWidget(test_button)
        return panel

    # ------------------------------------------------------------------
    # Центральная колонка
    # ------------------------------------------------------------------
    def _build_test_panel(self) -> SectionPanel:
        panel = SectionPanel("Тестирование детекторов")
        self.test_tabs = QTabWidget()
        self.test_tabs.setDocumentMode(True)
        self.test_tabs.setUsesScrollButtons(True)
        self.test_tabs.setElideMode(Qt.TextElideMode.ElideRight)

        for defect, stages in (
            ("Овальность", self._ovality_stages()),
            ("Вкрапления", self._inclusions_stages()),
            ("Непрокрас", self._inpaint_stages()),
            ("Облой", self._obloy_stages()),
            ("Недолив", self._underfill_stages()),
        ):
            self.test_tabs.addTab(self._pipeline_page(stages), defect)

        panel.body.addWidget(self.test_tabs)
        return panel

    def _pipeline_page(self, stages: list[Stage]) -> QWidget:
        """Горизонтальный конвейер: картинки, подписи и параметры этапов."""
        content = QWidget()
        content.setObjectName("PipelineContent")
        grid = QGridLayout(content)
        grid.setContentsMargins(em(0.2), em(0.2), em(0.2), em(0.2))
        grid.setHorizontalSpacing(em(0.3))
        grid.setVerticalSpacing(em(0.2))
        grid.setRowStretch(0, 0)
        grid.setRowMinimumHeight(0, em(15))
        grid.setRowStretch(3, 1)

        for column, stage in enumerate(stages):
            image = AspectImage(load_pixmap(stage.image)) if stage.image else AspectImage()
            grid.addWidget(image, 0, column)
            grid.addWidget(caption(stage.title), 1, column)
            grid.addWidget(self._params_widget(stage), 2, column)
            grid.setColumnMinimumWidth(column, em(18.75))
            grid.setColumnStretch(column, 0)

        # Свободная колонка забирает лишнюю ширину, этапы остаются фиксированными.
        grid.setColumnStretch(len(stages), 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(content)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        return scroll

    @staticmethod
    def _params_widget(stage: Stage) -> QWidget:
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.35))
        grid.setVerticalSpacing(em(0.25))
        grid.setColumnStretch(1, 1)

        if stage.result is not None:
            result = QLabel(stage.result)
            result.setObjectName("ResultBig")
            result.setAlignment(Qt.AlignmentFlag.AlignCenter)
            result.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            grid.addWidget(result, 0, 0, 1, 2)
            return host

        for row, (label_text, widget) in enumerate(stage.params):
            if label_text:
                label = QLabel(label_text)
                label.setObjectName("ParamLabel")
                label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                label.setWordWrap(True)
                if not isinstance(widget, QCheckBox):
                    widget.setMaximumWidth(em(8))
                grid.addWidget(label, row, 0)
                grid.addWidget(widget, row, 1)
            else:
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                grid.addWidget(widget, row, 0, 1, 2, Qt.AlignmentFlag.AlignHCenter)

        # Свободное место уходит вниз, поэтому поля всех этапов
        # выровнены по верхнему краю независимо от их количества.
        grid.setRowStretch(len(stage.params), 1)
        return host

    # ------------------------------------------------------------------
    # Описание этапов по дефектам
    # ------------------------------------------------------------------
    @staticmethod
    def _ovality_stages() -> list[Stage]:
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Оценка овальности", [("Коэффициент овальности:", dspin(0.960, 0.0, 1.0, 3, 0.001))]),
            Stage("Итог", result="NONE"),
        ]

    @staticmethod
    def _inclusions_stages() -> list[Stage]:
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Регион", [("Коэффициент от радиуса крышки:", dspin(0.95, 0.0, 1.0, 2, 0.01))]),
            Stage(
                "Адаптивная бинаризация",
                [
                    ("Тип алгоритма:", combo(["MEAN_C", "GAUSSIAN_C"])),
                    ("Тип бинаризации:", combo(["BINARY", "BINARY_INV"])),
                    ("Размер окна:", spin(21, 3, 999)),
                    ("Сдвиг фильтра:", spin(2, 0, 255)),
                ],
            ),
            Stage(
                "Морфология",
                [
                    ("Тип морфологии:", combo(["OPEN", "CLOSE"])),
                    ("Размер ядра:", spin(3, 1, 99)),
                    ("Тип структурирующего элемента:", combo(["ELLIPSE", "RECT"])),
                    ("Количество итераций:", spin(1, 1, 99)),
                ],
            ),
            Stage(
                "Ограничения размеров вкраплений",
                [
                    ("Минимальная площадь вкрапления:", spin(10, 0, 100000)),
                    ("Максимальная площадь вкрапления:", spin(1000, 0, 100000)),
                    ("Коэффициент округлости вкраплений:", dspin(0.5, 0.0, 1.0, 2, 0.01)),
                ],
            ),
            Stage("Итог", result="NONE"),
        ]

    @staticmethod
    def _inpaint_stages() -> list[Stage]:
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage(
                "Ограничение значений каналов",
                [
                    ("Мин. коэф. S-канала:", dspin(0.0, 0.0, 1.0, 2, 0.01)),
                    ("Макс. коэф. S-канала:", dspin(0.5, 0.0, 1.0, 2, 0.01)),
                    ("Мин. коэф. V-канала:", dspin(0.3, 0.0, 1.0, 2, 0.01)),
                    ("Макс. коэф. V-канала:", dspin(1.0, 0.0, 1.0, 2, 0.01)),
                ],
            ),
            Stage("Обрезка по крышке"),
            Stage(
                "Ограничения характеристик непрокраса",
                [
                    ("Минимальная площадь непрокраса:", spin(10, 0, 100000)),
                    ("Близость к белому (от 1 до 255)", spin(200, 1, 255)),
                ],
            ),
            Stage("Итог", result="NONE"),
        ]

    @staticmethod
    def _obloy_stages() -> list[Stage]:
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage("Определение зоны анализа", [("Смещение от контура крышки:", spin(5, 0, 999))]),
            Stage("Маска крышки"),
            Stage("Предпологаемый облой"),
            Stage(
                "Фильтрация шума в зоне поиска",
                [("Фильтрация шумов:", combo(["MEDIAN", "GAUSSIAN", "BILATERAL"]))],
            ),
            Stage(
                "Морфология",
                [
                    ("Тип морфологии:", combo(["OPEN", "CLOSE"])),
                    ("Размер ядра:", spin(3, 1, 99)),
                    ("Тип структурирующего элемента:", combo(["ELLIPSE", "RECT"])),
                    ("Количество итераций:", spin(1, 1, 99)),
                ],
            ),
            Stage("Огранчения размеров облоя", [("Минимальный размер облоя:", spin(10, 0, 100000))]),
            Stage("Итог", result="NONE"),
        ]

    @staticmethod
    def _underfill_stages() -> list[Stage]:
        return [
            Stage("Оригинал", image="bottom.jpg"),
            Stage(
                "Цветокоррекция крышки",
                [
                    ("Цветокорр. крышки:", spin(128, 0, 255)),
                    ("Обесцветить фон:", checkbox("")),
                    ("Норм. яркость:", checkbox("")),
                    ("Сохр. деталей:", checkbox("")),
                ],
            ),
            Stage("Обрезка коронки", [("Часть радиуса для обрезки коронки:", dspin(0.8, 0.0, 1.0, 2, 0.01))]),
            Stage(
                "Маска кольца",
                [
                    ("Внутренний отступ:", spin(5, 0, 999)),
                    ("Коэффициент высоты коронки:", dspin(0.5, 0.0, 1.0, 2, 0.01)),
                ],
            ),
            Stage("Разворот коронки", [("Ширина вырезанной коронки:", spin(100, 0, 9999))]),
            Stage("Сигнал (FFT)", [("Количество зубцов на коронке:", spin(48, 0, 999))]),
            Stage("Итог", result="NONE"),
        ]

    # ------------------------------------------------------------------
    # Правая колонка
    # ------------------------------------------------------------------
    def _build_result_panel(self) -> SectionPanel:
        panel = SectionPanel("Результат поиска дефекта")
        panel.body.addWidget(caption("Финальный результат"))
        panel.body.addWidget(AspectImage(), 1)

        table = QTableWidget(len(DEFECTS), 2)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, header.ResizeMode.Stretch)
        header.setSectionResizeMode(1, header.ResizeMode.ResizeToContents)

        for row, defect in enumerate(DEFECTS):
            table.setItem(row, 0, QTableWidgetItem(defect))
            status = QTableWidgetItem("OK")
            status.setForeground(QColor(OK_COLOR))
            status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, 1, status)

        panel.body.addWidget(table)
        return panel

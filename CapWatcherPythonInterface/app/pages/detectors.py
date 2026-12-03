"""Вкладка «Детекторы»: конвейер обработки и тестирование детекторов."""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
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

from Settings import CAMERA_TYPES, DETECTOR_SETTINGS_FOLDER

from ..assets import AspectImage, load_pixmap
from ..theme import OK_COLOR, em
from ..widgets import (
    PageTopBar,
    SectionPanel,
    StageCard,
    button,
    caption,
    checkbox,
    combo,
    dspin,
    spin,
)

DEFECTS = ["Овальность", "Вкрапления", "Непрокрас", "Облой", "Недолив"]


@dataclass
class Stage:
    title: str
    params: list[tuple[str | None, QWidget]] = field(default_factory=list)
    result: str | None = None
    image: str | None = None


class StageGrid(QWidget):
    """Сетка карточек этапов с выровненными подписями и параметрами.

    Высота подписи и блока параметров одинакова у всех карточек одной
    вкладки, поэтому картинки всегда одного размера.
    """

    def __init__(
        self,
        cards: list[StageCard],
        columns: int,
        rows: int,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PipelineContent")
        self._cards = cards
        self._equalizing = False

        grid = QGridLayout(self)
        grid.setContentsMargins(em(0.2), em(0.2), em(0.2), em(0.2))
        grid.setHorizontalSpacing(em(0.45))
        grid.setVerticalSpacing(em(0.45))

        for index, card in enumerate(cards):
            card.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Expanding,
            )
            grid.addWidget(card, index // columns, index % columns)

        # Пустые ячейки удерживают одинаковое число столбцов во всех вкладках.
        for index in range(len(cards), columns * rows):
            placeholder = QWidget()
            placeholder.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Ignored,
            )
            grid.addWidget(placeholder, index // columns, index % columns)

        for column in range(columns):
            grid.setColumnStretch(column, 1)
        for row in range(rows):
            grid.setRowStretch(row, 1)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._equalize()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().showEvent(event)
        self._equalize()

    def _equalize(self) -> None:
        if self._equalizing or not self._cards:
            return
        self._equalizing = True
        try:
            card = self._cards[0]
            width = card.width()
            if width <= 1:
                return
            inner_width = max(
                1,
                width
                - card.contentsMargins().left()
                - card.contentsMargins().right(),
            )
            title_height = 0
            params_height = 0

            for item in self._cards:
                title_height = max(
                    title_height,
                    self._required_height(item.title_label, inner_width),
                )
                if item.params_widget is not None:
                    params_height = max(
                        params_height,
                        self._required_height(item.params_widget, inner_width),
                    )

            for item in self._cards:
                item.title_label.setFixedHeight(title_height)
                if item.params_widget is not None:
                    item.params_widget.setFixedHeight(params_height)
        finally:
            self._equalizing = False

    @staticmethod
    def _required_height(widget: QWidget, width: int) -> int:
        height = widget.heightForWidth(width)
        if height <= 0:
            height = widget.sizeHint().height()
        return max(height, widget.sizeHint().height())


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

        self.camera_combo = QComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(11))
        top.controls.addWidget(self.camera_combo)

        top.controls.addWidget(QLabel("Настройки детектора:"))
        self.detector_combo = QComboBox()
        self.detector_combo.setObjectName("WhiteCombo")
        self.detector_combo.addItems(["settings_1", "settings_2", "settings_3"])
        self.detector_combo.setMinimumWidth(em(11))
        top.controls.addWidget(self.detector_combo)

        top.controls.addWidget(QLabel("Название:"))
        self.name_edit = QLineEdit("Стандартные настройки")
        self.name_edit.setMinimumWidth(em(16))
        self.name_edit.setMaximumWidth(em(30))
        top.controls.addWidget(self.name_edit)

        top.controls.addWidget(button("Сохранить"))

        open_button = button("Открыть", "secondary")
        open_button.clicked.connect(self._open_settings_folder)
        top.controls.addWidget(open_button)
        top.controls.addStretch(1)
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

    def _open_settings_folder(self) -> None:
        DETECTOR_SETTINGS_FOLDER.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(DETECTOR_SETTINGS_FOLDER))
        )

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
        """Сетка этапов: до двух рядов с вертикальной прокруткой при нехватке места."""
        cards = [
            StageCard(
                stage.title,
                pixmap=load_pixmap(stage.image) if stage.image else None,
                params_widget=self._params_widget(stage),
                min_image_height_em=6,
            )
            for stage in stages
        ]

        # Фиксированные четыре столбца дают одинаковый размер карточек
        # и картинок на всех вкладках детекторов.
        columns = 4
        rows = max(2, (len(cards) + columns - 1) // columns)
        content = StageGrid(cards, columns, rows)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(content)
        return scroll

    @staticmethod
    def _params_widget(stage: Stage) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.15))

        if stage.result is not None:
            result = QLabel(stage.result)
            result.setObjectName("ResultBig")
            result.setAlignment(Qt.AlignmentFlag.AlignCenter)
            result.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Expanding,
            )
            layout.addWidget(result, 1)
            return host

        for label_text, widget in stage.params:
            if label_text:
                label = QLabel(label_text)
                label.setObjectName("ParamLabel")
                label.setAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
                label.setWordWrap(True)
                layout.addWidget(label)
            widget.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            layout.addWidget(widget)

        # Параметры прижаты к верху, а свободная высота остаётся у картинки.
        layout.addStretch(1)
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
        panel.body.addWidget(AspectImage(), 3)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(0)
        title = QLabel("Обнаруженные дефекты")
        title.setObjectName("SectionTitle")
        title.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        header_row.addWidget(title)
        panel.body.addLayout(header_row)

        table = QTableWidget(len(DEFECTS), 2)
        table.setObjectName("ResultsTable")
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        table.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        table.setMinimumHeight(0)

        header = table.horizontalHeader()
        header.setVisible(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        vertical = table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical.setMinimumSectionSize(em(0.8))

        for row, defect in enumerate(DEFECTS):
            table.setItem(row, 0, QTableWidgetItem(defect))
            status = QTableWidgetItem("OK")
            status.setForeground(QColor(OK_COLOR))
            status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, 1, status)

        panel.body.addWidget(table, 1)
        return panel

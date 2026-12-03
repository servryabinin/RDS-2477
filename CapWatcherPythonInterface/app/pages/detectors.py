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


class StageStrip(QScrollArea):
    """Одна строка карточек этапов с горизонтальной прокруткой.

    Пикчер-бокс занимает 2/3 ширины и высоты видимой панели. Параметры
    находятся под картинкой и при нехватке места прокручиваются вертикально.
    """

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

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._sync_sizes()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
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
        content_margins = content.layout().contentsMargins()
        card_layout = self._cards[0].layout()
        card_margins = card_layout.contentsMargins()

        image_width = max(1, round(panel_width * 2 / 3))
        image_height = max(1, round(panel_height * 2 / 3))
        card_width = image_width + card_margins.left() + card_margins.right()
        card_height = max(
            1,
            panel_height - content_margins.top() - content_margins.bottom(),
        )

        for card in self._cards:
            card.setFixedSize(card_width, card_height)
            card.set_image_size(image_width, image_height)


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
        """Одна строка этапов с горизонтальной и вертикальной прокруткой."""
        cards = [
            StageCard(
                stage.title,
                pixmap=load_pixmap(stage.image) if stage.image else None,
                params_widget=self._params_widget(stage),
                params_scroll=True,
            )
            for stage in stages
        ]
        return StageStrip(cards)

    @staticmethod
    def _params_widget(stage: Stage) -> QWidget:
        host = QWidget()
        layout = QGridLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(em(0.45))
        layout.setVerticalSpacing(em(0.3))
        layout.setColumnStretch(0, 1)

        if stage.result is not None:
            result = QLabel(stage.result)
            result.setObjectName("ResultBig")
            result.setAlignment(Qt.AlignmentFlag.AlignCenter)
            result.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Expanding,
            )
            layout.addWidget(result, 0, 0, 1, 2)
            layout.setRowStretch(0, 1)
            return host

        for row, (label_text, widget) in enumerate(stage.params):
            if label_text:
                label = QLabel(label_text)
                label.setObjectName("ParamLabel")
                label.setAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
                label.setWordWrap(True)
                layout.addWidget(label, row, 0)
                widget.setMaximumWidth(em(12))
                widget.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Fixed,
                )
                layout.addWidget(widget, row, 1)
            else:
                widget.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Fixed,
                )
                layout.addWidget(
                    widget,
                    row,
                    0,
                    1,
                    2,
                    Qt.AlignmentFlag.AlignLeft,
                )

        # Параметры прижаты к верху, а свободная высота остаётся у картинки.
        layout.setRowStretch(len(stage.params), 1)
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

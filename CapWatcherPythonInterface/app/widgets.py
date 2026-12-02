"""Общие виджеты интерфейса CapWatcher.

Ни один виджет не задаёт абсолютных координат и пиксельных размеров:
всё строится компоновками (QHBoxLayout/QVBoxLayout/QGridLayout) с
относительными коэффициентами растяжения, а отступы считаются в em.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .assets import AspectImage, load_pixmap
from .theme import MUTED, OK_COLOR, em


# ---------------------------------------------------------------------------
# Мелкие помощники
# ---------------------------------------------------------------------------
def restyle(widget: QWidget) -> None:
    """Переприменяет QSS после смены objectName."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def caption(text: str, align=Qt.AlignmentFlag.AlignHCenter) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Caption")
    label.setAlignment(align | Qt.AlignmentFlag.AlignVCenter)
    label.setWordWrap(True)
    return label


def muted(text: str = "", align=Qt.AlignmentFlag.AlignLeft) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Muted")
    label.setAlignment(align | Qt.AlignmentFlag.AlignVCenter)
    return label


def button(text: str, kind: str = "accent") -> QPushButton:
    result = QPushButton(text)
    if kind == "secondary":
        result.setObjectName("Secondary")
    elif kind == "muted":
        result.setObjectName("MutedButton")
    elif kind == "dark":
        result.setObjectName("DarkButton")
    elif kind == "small":
        result.setObjectName("SmallButton")
    return result


def combo(items: list[str], current: int = 0) -> QComboBox:
    box = QComboBox()
    box.addItems(items)
    box.setCurrentIndex(min(current, len(items) - 1))
    return box


def spin(value: int = 0, minimum: int = 0, maximum: int = 65535) -> QSpinBox:
    box = QSpinBox()
    box.setRange(minimum, maximum)
    box.setValue(value)
    box.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return box


def dspin(value: float, minimum: float = 0.0, maximum: float = 1000.0,
          decimals: int = 3, step: float = 0.01) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setDecimals(decimals)
    box.setSingleStep(step)
    box.setValue(value)
    box.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return box


def labeled(text: str, widget: QWidget) -> QWidget:
    """Подпись слева, поле справа (растягивается)."""
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(em(0.35))
    row.addWidget(QLabel(text))
    row.addWidget(widget, 1)
    return holder


def checkbox(text: str, checked: bool = False) -> QCheckBox:
    box = QCheckBox(text)
    box.setChecked(checked)
    return box


def separator() -> QFrame:
    line = QFrame()
    line.setObjectName("Separator")
    line.setFrameShape(QFrame.Shape.NoFrame)
    return line


def form_grid() -> QGridLayout:
    """Сетка «подпись — поле» с растягиванием поля."""
    grid = QGridLayout()
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(em(0.45))
    grid.setVerticalSpacing(em(0.3))
    grid.setColumnStretch(1, 1)
    return grid


def section_header(title: str) -> QFrame:
    """Заголовок карточки: акцентная подпись без цветной плашки."""
    header = QFrame()
    header.setObjectName("CardHeader")
    layout = QHBoxLayout(header)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(em(0.25))
    label = QLabel(title)
    label.setObjectName("SectionTitle")
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    label.setWordWrap(True)
    layout.addWidget(label, 1)
    return header


# ---------------------------------------------------------------------------
# Потоковая компоновка (переносит элементы по строкам при нехватке ширины)
# ---------------------------------------------------------------------------
class FlowLayout(QLayout):
    """Раскладывает виджеты слева направо и переносит их на новую строку."""

    def __init__(self, parent=None, margin: int = 0, spacing: int = -1) -> None:
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item) -> None:  # noqa: N802 (Qt API)
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802 (Qt API)
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):  # noqa: N802 (Qt API)
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):  # noqa: N802 (Qt API)
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 (Qt API)
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 (Qt API)
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 (Qt API)
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt API)
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802 (Qt API)
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y = effective.x(), effective.y()
        line_height = 0
        spacing = self._spacing
        for item in self._items:
            if spacing < 0:
                spacing = self._smart_spacing()
            if spacing < 0:
                spacing = em(0.4)
            hint = item.sizeHint()
            next_x = x + hint.width() + spacing
            if next_x - spacing > effective.right() and line_height > 0:
                x = effective.x()
                y += line_height + spacing
                next_x = x + hint.width() + spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + margins.bottom()

    def _smart_spacing(self) -> int:
        parent = self.parent()
        if parent is None:
            return em(0.4)
        if isinstance(parent, QWidget):
            return parent.style().pixelMetric(QStyle.PixelMetric.PM_LayoutHorizontalSpacing)
        return em(0.4)


# ---------------------------------------------------------------------------
# Карточка с акцентным заголовком
# ---------------------------------------------------------------------------
class SectionPanel(QFrame):
    """Белая карточка со скруглением и акцентным заголовком."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(em(0.85), em(0.75), em(0.85), em(0.8))
        outer.setSpacing(em(0.4))
        outer.addWidget(section_header(title))

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(em(0.45))
        outer.addLayout(self.body, 1)


# ---------------------------------------------------------------------------
# Шапка приложения
# ---------------------------------------------------------------------------
class HeaderBar(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Header")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(em(1.15), em(0.55), em(1.15), em(0.55))
        layout.setSpacing(em(1.0))

        left = QVBoxLayout()
        left.setSpacing(em(0.1))
        title = QLabel("CapWatcher")
        title.setObjectName("AppTitle")
        subtitle = QLabel("Система детекции дефектов крышек — 6 камер")
        subtitle.setObjectName("AppSubtitle")
        left.addWidget(title)
        left.addWidget(subtitle)
        layout.addLayout(left)
        layout.addStretch(1)

        right = QVBoxLayout()
        right.setSpacing(em(0.15))

        status_row = QHBoxLayout()
        status_row.setSpacing(em(0.45))
        status_row.addStretch(1)
        self.streams_label = QLabel("Потоки: 0/6 активно")
        self.streams_label.setObjectName("HeaderPill")
        self.module_label = QLabel("Модуль: не подключён")
        self.module_label.setObjectName("HeaderPill")
        status_row.addWidget(self.streams_label)
        status_row.addWidget(self.module_label)
        right.addLayout(status_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(em(0.6))
        action_row.addStretch(1)
        self.operator_label = QLabel("Технолог - 300 секунд")
        self.operator_label.setObjectName("HeaderText")
        self.exit_button = QPushButton("Выход")
        self.exit_button.setObjectName("HeaderButton")
        action_row.addWidget(self.operator_label)
        action_row.addWidget(self.exit_button)
        right.addLayout(action_row)

        layout.addLayout(right)

        logo = QLabel()
        logo.setObjectName("Logo")
        pixmap = load_pixmap("logo.png")
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaledToHeight(em(2.6), Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(logo)

    def set_streams(self, active: int, total: int = 6) -> None:
        self.streams_label.setText(f"Потоки: {active}/{total} активно")
        self.streams_label.setObjectName("HeaderPillActive" if active else "HeaderPill")
        restyle(self.streams_label)

    def set_module_connected(self, connected: bool) -> None:
        self.module_label.setText("Модуль: подключён" if connected else "Модуль: не подключён")
        self.module_label.setObjectName("HeaderPillOn" if connected else "HeaderPill")
        restyle(self.module_label)


# ---------------------------------------------------------------------------
# Карточка камеры на «Главной»
# ---------------------------------------------------------------------------
class CameraTile(QFrame):
    streamChanged = Signal(bool)
    analysisChanged = Signal(bool)

    def __init__(self, title: str, image_name: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CameraTile")
        self._stream = False
        self._analysis = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.35), em(0.35), em(0.35), em(0.35))
        layout.setSpacing(em(0.25))

        title_label = QLabel(title)
        title_label.setObjectName("CameraTitle")
        layout.addWidget(title_label)

        self.image = AspectImage(load_pixmap(image_name))
        layout.addWidget(self.image, 1)

        footer = QHBoxLayout()
        footer.setSpacing(em(0.35))
        self.status = muted("Поток выключен")
        footer.addWidget(self.status)
        footer.addStretch(1)
        self.stream_button = QPushButton("Поток: выкл")
        self.stream_button.setObjectName("TileButton")
        self.analysis_button = QPushButton("Анализ: выкл")
        self.analysis_button.setObjectName("TileButton")
        footer.addWidget(self.stream_button)
        footer.addWidget(self.analysis_button)
        layout.addLayout(footer)

        self.stream_button.clicked.connect(lambda: self.set_stream(not self._stream))
        self.analysis_button.clicked.connect(lambda: self.set_analysis(not self._analysis))

    def is_streaming(self) -> bool:
        return self._stream

    def is_analysis_on(self) -> bool:
        return self._analysis

    def set_stream(self, enabled: bool) -> None:
        self._stream = enabled
        self.stream_button.setText("Поток: вкл" if enabled else "Поток: выкл")
        self.stream_button.setObjectName("TileButtonOn" if enabled else "TileButton")
        restyle(self.stream_button)
        self.status.setText("Поток включён" if enabled else "Поток выключен")
        self.streamChanged.emit(enabled)

    def set_analysis(self, enabled: bool) -> None:
        self._analysis = enabled
        self.analysis_button.setText("Анализ: вкл" if enabled else "Анализ: выкл")
        self.analysis_button.setObjectName("TileButtonOn" if enabled else "TileButton")
        restyle(self.analysis_button)
        self.analysisChanged.emit(enabled)


# ---------------------------------------------------------------------------
# Карточка этапа обработки
# ---------------------------------------------------------------------------
class StageCard(QFrame):
    """Этап обработки: картинка, подпись и (опционально) параметры.

    param_rows задаёт одинаковую высоту блока параметров для всех карточек
    ряда — картинки выравниваются независимо от числа полей.
    """

    def __init__(
        self,
        title: str,
        *,
        image_first: bool = False,
        params: list[tuple[str | None, QWidget]] | None = None,
        param_rows: int = 0,
        min_width_em: float | None = None,
        pixmap: QPixmap | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StageCard")
        params = params or []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        layout.setSpacing(em(0.25))

        title_label = caption(title)
        self.image = AspectImage(pixmap) if pixmap is not None else AspectImage()

        if image_first:
            layout.addWidget(self.image, 1)
            layout.addWidget(title_label)
        else:
            layout.addWidget(title_label)
            layout.addWidget(self.image, 1)

        if param_rows > 0:
            layout.addWidget(self._build_params(params, param_rows))
        if min_width_em is not None:
            self.setMinimumWidth(em(min_width_em))

    @staticmethod
    def _build_params(params: list[tuple[str | None, QWidget]], rows: int) -> QWidget:
        area = QWidget()
        grid = QGridLayout(area)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(em(0.35))
        grid.setVerticalSpacing(em(0.15))
        grid.setColumnStretch(1, 1)

        sample_row_height = QSpinBox().sizeHint().height()
        for index, (label_text, widget) in enumerate(params):
            if label_text:
                label = QLabel(label_text)
                label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(label, index, 0)
                grid.addWidget(widget, index, 1)
            else:
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                grid.addWidget(widget, index, 0, 1, 2, Qt.AlignmentFlag.AlignHCenter)

        area.setFixedHeight(rows * sample_row_height + max(0, rows - 1) * em(0.15))
        return area


# ---------------------------------------------------------------------------
# Карточка настроек камеры
# ---------------------------------------------------------------------------
class CameraSettingsCard(QFrame):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CameraSettingsCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.5), em(0.45), em(0.5), em(0.5))
        layout.setSpacing(em(0.25))

        header = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("CameraTitle")
        header.addWidget(title_label)
        header.addStretch(1)
        header.addWidget(button("Сохранить", "small"))
        layout.addLayout(header)

        # Профиль
        profile = QGroupBox("Профиль")
        profile_form = QGridLayout(profile)
        profile_form.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        profile_form.setHorizontalSpacing(em(0.4))
        profile_form.setVerticalSpacing(em(0.2))
        profile_form.setColumnStretch(1, 1)
        profile_form.addWidget(QLabel("Профиль:"), 0, 0)
        profile_form.addWidget(combo(["settings_1", "settings_2", "settings_3"]), 0, 1)
        profile_form.addWidget(QLabel("Название:"), 1, 0)
        name = QLineEdit(f"Камера - {title}")
        profile_form.addWidget(name, 1, 1)
        layout.addWidget(profile)

        # Подключение
        connection = QGroupBox("Подключение")
        connection_form = QGridLayout(connection)
        connection_form.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        connection_form.setHorizontalSpacing(em(0.4))
        connection_form.setVerticalSpacing(em(0.2))
        connection_form.setColumnStretch(1, 1)
        connection_form.addWidget(QLabel("IP-адрес:"), 0, 0)
        connection_form.addWidget(QLineEdit("192.168.0.10"), 0, 1)
        self.connect_button = button("Подключиться")
        self.connect_state = muted("Не подключена", Qt.AlignmentFlag.AlignRight)
        connection_form.addWidget(self.connect_button, 1, 0)
        connection_form.addWidget(self.connect_state, 1, 1)
        layout.addWidget(connection)

        # Параметры кадра
        frame = QGroupBox("Параметры кадра")
        frame_form = QGridLayout(frame)
        frame_form.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        frame_form.setHorizontalSpacing(em(0.4))
        frame_form.setVerticalSpacing(em(0.2))
        frame_form.setColumnStretch(1, 1)
        frame_fields = [
            ("Ширина, px:", spin(1920, 16, 65535)),
            ("Высота, px:", spin(1080, 16, 65535)),
            ("Выдержка, мкс:", spin(10000, 100, 1_000_000)),
            ("Насыщенность:", spin(128, 0, 255)),
        ]
        for row, (label_text, widget) in enumerate(frame_fields):
            frame_form.addWidget(QLabel(label_text), row, 0)
            frame_form.addWidget(widget, row, 1)
        layout.addWidget(frame)
        layout.addStretch(1)

        apply_button = button("Применить", "dark")
        layout.addWidget(apply_button)

        self._connected = False
        self.connect_button.clicked.connect(self._toggle_connection)

    def _toggle_connection(self) -> None:
        self._connected = not self._connected
        self.connect_button.setText("Отключиться" if self._connected else "Подключиться")
        self.connect_state.setText("Подключена" if self._connected else "Не подключена")
        self.connect_state.setObjectName("OkText" if self._connected else "Muted")
        restyle(self.connect_state)


# ---------------------------------------------------------------------------
# Таблица статусов подключений
# ---------------------------------------------------------------------------
class StatusTable(QTableWidget):
    def __init__(self, rows: list[tuple[str, str]], parent=None) -> None:
        super().__init__(len(rows), 2, parent)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(em(1.7))
        self.horizontalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(0, self.horizontalHeader().ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, self.horizontalHeader().ResizeMode.ResizeToContents)
        for index, (name, status) in enumerate(rows):
            name_item = QTableWidgetItem(name)
            status_item = QTableWidgetItem(status)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            status_item.setForeground(QColor(self._status_color(status)))
            self.setItem(index, 0, name_item)
            self.setItem(index, 1, status_item)

    @staticmethod
    def _status_color(status: str) -> str:
        inactive = status.startswith("Отключ") or status.startswith("Не подключ")
        return MUTED if inactive else OK_COLOR

    def set_row_status(self, row: int, status: str) -> None:
        item = self.item(row, 1)
        if item is None:
            return
        item.setText(status)
        item.setForeground(QColor(self._status_color(status)))


# ---------------------------------------------------------------------------
# Таблица дефектов
# ---------------------------------------------------------------------------
DEFECTS = ["Овальность", "Вкрапления", "Непрокрас", "Облой", "Недолив"]


class DefectTable(QTableWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(len(DEFECTS), 4, parent)
        self.setHorizontalHeaderLabels(["Название дефекта", "Количество", "Время", "Процент, %"])
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(em(1.7))
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, header.ResizeMode.Stretch)
        for column in range(1, 4):
            header.setSectionResizeMode(column, header.ResizeMode.ResizeToContents)
        for row, defect in enumerate(DEFECTS):
            self.setItem(row, 0, QTableWidgetItem(defect))
            for column in range(1, 4):
                item = QTableWidgetItem("0")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(row, column, item)


# ---------------------------------------------------------------------------
# Результаты инспекции для одной области (общие / камера)
# ---------------------------------------------------------------------------
class ResultsView(QWidget):
    def __init__(self, scope: str, parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(em(0.2), em(0.2), em(0.2), em(0.2))
        layout.setSpacing(em(0.8))

        left = QVBoxLayout()
        left.setSpacing(em(0.3))
        left.addWidget(caption(f"Общие результаты — {scope}"))

        form = QGridLayout()
        form.setHorizontalSpacing(em(0.4))
        form.setVerticalSpacing(em(0.25))
        form.setColumnStretch(1, 1)
        rows = [
            ("Общее кол-во крышек:", "0"),
            ("Кол-во ОК:", "0"),
            ("Кол-во NG:", "0"),
            ("Процент ОК, %:", "0"),
            ("Процент NG, %:", "0"),
            ("Общее время:", ""),
        ]
        for index, (label_text, value) in enumerate(rows):
            form.addWidget(QLabel(label_text), index, 0)
            field = QLineEdit(value)
            field.setReadOnly(True)
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            form.addWidget(field, index, 1)
        left.addLayout(form)
        left.addStretch(1)

        right = QVBoxLayout()
        right.setSpacing(em(0.3))
        right.addWidget(caption(f"Результаты по дефектам — {scope}"))
        right.addWidget(DefectTable(), 1)

        layout.addLayout(left, 45)
        layout.addLayout(right, 55)


# ---------------------------------------------------------------------------
# Управление инспекцией
# ---------------------------------------------------------------------------
class AssignmentsPanel(QWidget):
    startAll = Signal()
    stopAll = Signal()
    analysisAllOn = Signal()
    analysisAllOff = Signal()

    def __init__(self, cameras: list[str], parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.35))

        buttons = QGridLayout()
        buttons.setSpacing(em(0.3))
        start_button = button("▶ Запустить все потоки")
        stop_button = button("■ Остановить все потоки", "muted")
        analysis_on = button("▶ Включить анализ у всех")
        analysis_off = button("■ Выключить анализ у всех", "muted")
        buttons.addWidget(start_button, 0, 0)
        buttons.addWidget(stop_button, 0, 1)
        buttons.addWidget(analysis_on, 1, 0)
        buttons.addWidget(analysis_off, 1, 1)
        layout.addLayout(buttons)

        start_button.clicked.connect(self.startAll.emit)
        stop_button.clicked.connect(self.stopAll.emit)
        analysis_on.clicked.connect(self.analysisAllOn.emit)
        analysis_off.clicked.connect(self.analysisAllOff.emit)

        tabs = QTabWidget()
        tabs.setObjectName("DenseTabs")
        tabs.setDocumentMode(True)
        tabs.setUsesScrollButtons(True)
        tabs.setElideMode(Qt.TextElideMode.ElideNone)
        for camera in cameras:
            page = QWidget()
            grid = QGridLayout(page)
            grid.setContentsMargins(em(0.3), em(0.3), em(0.3), em(0.3))
            grid.setHorizontalSpacing(em(0.4))
            grid.setVerticalSpacing(em(0.2))
            for column, (title, options) in enumerate(
                (
                    ("Рецепт", ["settings_1", "settings_2", "settings_3"]),
                    ("Настройки", ["settings_1", "settings_2", "settings_3", "settings_4", "settings_5"]),
                    ("Что выводить", ["Все", "Только OK", "Только NG"]),
                )
            ):
                grid.addWidget(caption(title), 0, column)
                grid.addWidget(combo(options), 1, column)
                grid.setColumnStretch(column, 1)
            tabs.addTab(page, camera)
        layout.addWidget(tabs, 1)


# ---------------------------------------------------------------------------
# Верхняя панель вкладки (заголовок + строка управления)
# ---------------------------------------------------------------------------
class PageTopBar(QFrame):
    """Карточка с заголовком вкладки и строкой элементов управления."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(em(0.85), em(0.7), em(0.85), em(0.8))
        outer.setSpacing(em(0.4))
        outer.addWidget(section_header(title))

        host = QFrame()
        host.setObjectName("TopBar")
        self.controls = QHBoxLayout(host)
        self.controls.setContentsMargins(em(0.6), em(0.35), em(0.6), em(0.35))
        self.controls.setSpacing(em(0.45))
        outer.addWidget(host)


class TopBar(QFrame):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.85), em(0.7), em(0.85), em(0.8))
        layout.setSpacing(em(0.4))
        layout.addWidget(section_header(title))

        row = QFrame()
        row.setObjectName("TopBar")
        self.controls = QHBoxLayout(row)
        self.controls.setContentsMargins(em(0.6), em(0.35), em(0.6), em(0.35))
        self.controls.setSpacing(em(0.5))
        layout.addWidget(row)

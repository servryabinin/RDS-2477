"""Общие виджеты интерфейса CapWatcher.

Ни один виджет не задаёт абсолютных координат и пиксельных размеров:
всё строится компоновками (QHBoxLayout/QVBoxLayout/QGridLayout) с
относительными коэффициентами растяжения, а отступы считаются в em.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .assets import AspectImage, load_pixmap
from Enums import CameraType, ConnectionStatus, StreamState
from Settings import DefectType
from .theme import ACCENT, MUTED, OK_COLOR, em


# ---------------------------------------------------------------------------
# Мелкие помощники
# ---------------------------------------------------------------------------
class WheelSafeComboBox(QComboBox):
    """Выпадающий список, который не меняется от прокрутки колеса."""

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        event.ignore()


class WheelSafeSpinBox(QSpinBox):
    """Числовое поле, которое не меняется от прокрутки колеса."""

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        event.ignore()


class WheelSafeDoubleSpinBox(QDoubleSpinBox):
    """Дробное числовое поле без прокрутки значения колесом."""

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt API)
        event.ignore()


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
    box = WheelSafeComboBox()
    box.addItems(items)
    box.setCurrentIndex(min(current, len(items) - 1))
    return box


def spin(value: int = 0, minimum: int = 0, maximum: int = 65535) -> QSpinBox:
    box = WheelSafeSpinBox()
    box.setRange(minimum, maximum)
    box.setValue(value)
    box.setAlignment(Qt.AlignmentFlag.AlignLeft)
    return box


def dspin(value: float, minimum: float = 0.0, maximum: float = 1000.0,
          decimals: int = 3, step: float = 0.01) -> QDoubleSpinBox:
    box = WheelSafeDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setDecimals(decimals)
    box.setSingleStep(step)
    box.setValue(value)
    box.setAlignment(Qt.AlignmentFlag.AlignLeft)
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

        title = QLabel("CapWatcher")
        title.setObjectName("AppTitle")
        layout.addWidget(title)
        layout.addStretch(1)

        profile = QFrame()
        profile.setObjectName("ProfileBox")
        profile_layout = QVBoxLayout(profile)
        profile_layout.setContentsMargins(em(0.6), em(0.3), em(0.6), em(0.35))
        profile_layout.setSpacing(em(0.2))

        self.operator_label = QLabel("Технолог - 300 секунд")
        self.operator_label.setObjectName("HeaderText")
        self.operator_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        profile_layout.addWidget(self.operator_label)

        self.profile_button = QPushButton("Сменить профиль")
        self.profile_button.setObjectName("HeaderButton")
        profile_layout.addWidget(self.profile_button)

        layout.addWidget(profile)

        logo = QLabel()
        logo.setObjectName("Logo")
        pixmap = load_pixmap("logo.png")
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaledToHeight(em(2.6), Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(logo)


# ---------------------------------------------------------------------------
# Карточка камеры на «Главной»
# ---------------------------------------------------------------------------
class CameraTile(QFrame):
    streamChanged = Signal(bool)
    analysisChanged = Signal(bool)
    clicked = Signal(object)

    def __init__(
        self,
        camera: CameraType,
        serial_number: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("CameraTile")
        self.camera = camera
        self._stream = False
        self._analysis = False
        self._external_lock = False
        self.setMouseTracking(True)
        self.setProperty("hovered", False)
        self.setProperty("expanded", False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.35), em(0.35), em(0.35), em(0.35))
        layout.setSpacing(em(0.25))

        title_label = QLabel(f"{camera.label} - {serial_number or '—'}")
        title_label.setObjectName("CameraTitle")
        title_label.setToolTip(serial_number or "Серийный номер не задан")
        title_label.installEventFilter(self)
        title_label.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(title_label)

        self.image = AspectImage()
        self.image.installEventFilter(self)
        self.image.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.image, 1)

        footer = QHBoxLayout()
        footer.setSpacing(em(0.35))
        self.status = muted(StreamState.STOPPED.value)
        footer.addWidget(self.status)
        footer.addStretch(1)
        self.stream_button = QPushButton("Поток: выкл")
        self.stream_button.setObjectName("TileButton")
        self.analysis_button = QPushButton("Анализ: выкл")
        self.analysis_button.setObjectName("TileButton")
        self.analysis_button.setEnabled(False)
        footer.addWidget(self.stream_button)
        footer.addWidget(self.analysis_button)
        layout.addLayout(footer)

        self.stream_button.clicked.connect(lambda: self.set_stream(not self._stream))
        self.analysis_button.clicked.connect(lambda: self.set_analysis(not self._analysis))

    def is_streaming(self) -> bool:
        return self._stream

    def is_analysis_on(self) -> bool:
        return self._analysis

    def is_locked(self) -> bool:
        return self._external_lock

    def set_expanded(self, expanded: bool) -> None:
        self.setProperty("expanded", expanded)
        self.style().unpolish(self)
        self.style().polish(self)

    def _set_hovered(self, hovered: bool) -> None:
        if self.property("hovered") == hovered:
            return
        self.setProperty("hovered", hovered)
        self.style().unpolish(self)
        self.style().polish(self)

    def eventFilter(self, watched, event):  # noqa: N802 (Qt API)
        if event.type() == QEvent.Type.Enter:
            self._set_hovered(True)
        elif event.type() == QEvent.Type.Leave:
            self._set_hovered(self.rect().contains(self.mapFromGlobal(QCursor.pos())))
        elif (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.clicked.emit(self.camera)
            return True
        return super().eventFilter(watched, event)

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._set_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._set_hovered(False)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.camera)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _refresh_controls(self) -> None:
        self.stream_button.setEnabled(
            not self._analysis and not self._external_lock
        )
        self.analysis_button.setEnabled(
            self._stream and not self._external_lock
        )
        if self._external_lock:
            hint = "Камера используется на странице настроек"
            self.stream_button.setToolTip(hint)
            self.analysis_button.setToolTip(hint)
        elif self._analysis:
            self.stream_button.setToolTip("Сначала выключите анализ")
            self.analysis_button.setToolTip("")
        else:
            self.stream_button.setToolTip("")
            self.analysis_button.setToolTip("")

    def set_external_lock(self, locked: bool) -> None:
        """Блокирует управление камерой, пока её занимает другая страница."""
        self._external_lock = locked
        self._refresh_controls()

    def _refresh_status(self) -> None:
        if self._analysis:
            state = StreamState.ANALYSIS
        elif self._stream:
            state = StreamState.STREAMING
        else:
            state = StreamState.STOPPED
        self.status.setText(state.value)

    def set_stream(self, enabled: bool) -> None:
        if enabled and self._external_lock:
            return
        self._stream = enabled
        if not enabled and self._analysis:
            self.set_analysis(False)
        self.stream_button.setText("Поток: вкл" if enabled else "Поток: выкл")
        self.stream_button.setObjectName("TileButtonOn" if enabled else "TileButton")
        restyle(self.stream_button)
        self._refresh_controls()
        self._refresh_status()
        self.streamChanged.emit(enabled)

    def set_analysis(self, enabled: bool) -> None:
        if enabled and self._external_lock:
            return
        self._analysis = enabled
        self.analysis_button.setText("Анализ: вкл" if enabled else "Анализ: выкл")
        self.analysis_button.setObjectName("TileButtonOn" if enabled else "TileButton")
        restyle(self.analysis_button)
        self._refresh_controls()
        self._refresh_status()
        self.analysisChanged.emit(enabled)


# ---------------------------------------------------------------------------
# Карточка этапа обработки
# ---------------------------------------------------------------------------
class StageCard(QFrame):
    """Этап обработки: картинка, подпись и (опционально) параметры.

    param_rows задаёт одинаковую высоту блока параметров для всех карточек
    ряда — картинки выравниваются независимо от числа полей.
    params_scroll помещает параметры в собственную вертикальную прокрутку.
    """

    def __init__(
        self,
        title: str,
        *,
        image_first: bool = False,
        params: list[tuple[str | None, QWidget]] | None = None,
        param_rows: int = 0,
        params_widget: QWidget | None = None,
        params_scroll: bool = False,
        min_width_em: float | None = None,
        min_image_height_em: float | None = None,
        pixmap: QPixmap | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StageCard")
        params = params or []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(em(0.35), em(0.3), em(0.35), em(0.3))
        layout.setSpacing(em(0.25))

        self.title_label = caption(title)
        self.image = AspectImage(pixmap) if pixmap is not None else AspectImage()
        if min_image_height_em is not None:
            self.image.setMinimumHeight(em(min_image_height_em))
        self.params_widget = params_widget
        self.params_scroll_area = None

        if image_first:
            layout.addWidget(self.image, 1)
            layout.addWidget(self.title_label)
        else:
            layout.addWidget(self.title_label)
            layout.addWidget(self.image, 1)

        if params_widget is not None:
            if params_scroll:
                params_widget.setMinimumWidth(0)
                params_widget.setSizePolicy(
                    QSizePolicy.Policy.Ignored,
                    QSizePolicy.Policy.Preferred
                )

                area = QScrollArea()
                area.setWidgetResizable(True)
                area.setFrameShape(QScrollArea.Shape.NoFrame)

                area.setMinimumWidth(0)
                area.setSizePolicy(
                    QSizePolicy.Policy.Ignored,
                    QSizePolicy.Policy.Expanding
                )

                area.setHorizontalScrollBarPolicy(
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                )
                area.setVerticalScrollBarPolicy(
                    Qt.ScrollBarPolicy.ScrollBarAsNeeded
                )

                area.setWidget(params_widget)
                self.params_scroll_area = area
                layout.addWidget(area, 1)
            else:
                layout.addWidget(params_widget)
        elif param_rows > 0:
            layout.addWidget(self._build_params(params, param_rows))
        if min_width_em is not None:
            self.setMinimumWidth(em(min_width_em))

    def set_image_size(self, width: int, height: int) -> None:
        self.image.setFixedSize(max(1, width), max(1, height))

    def set_title(self, text: str) -> None:
        self.title_label.setText(text)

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
                label.setWordWrap(True)
                label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if not isinstance(widget, QCheckBox):
                    widget.setMaximumWidth(em(8))
                grid.addWidget(label, index, 0)
                grid.addWidget(widget, index, 1)
            else:
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                grid.addWidget(widget, index, 0, 1, 2, Qt.AlignmentFlag.AlignHCenter)

        area.setFixedHeight(rows * sample_row_height + max(0, rows - 1) * em(0.15))
        return area


# ---------------------------------------------------------------------------
# Таблица статусов подключений
# ---------------------------------------------------------------------------
class StatusTable(QTableWidget):
    """Оборудование, состояние подключения и текущий режим работы."""

    def __init__(
        self,
        rows: list[tuple[str, str, str]],
        parent=None,
    ) -> None:
        super().__init__(len(rows), 3, parent)
        self.setHorizontalHeaderLabels(
            ["Оборудование", "Статус подключения", "Состояние"]
        )
        self.setObjectName("StatusTable")
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(0)

        header = self.horizontalHeader()
        for column in range(3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        header.setHighlightSections(False)

        vertical = self.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vertical.setMinimumSectionSize(em(2.4))
        vertical.setDefaultSectionSize(em(2.4))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        for index, (name, connection, state) in enumerate(rows):
            self.setItem(index, 0, QTableWidgetItem(name))
            self.setItem(index, 1, self._make_item(connection, self._connection_color(connection)))
            self.setItem(index, 2, self._make_item(state, self._state_color(state)))

    @staticmethod
    def _make_item(text: str, color: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setForeground(QColor(color))
        return item

    @staticmethod
    def _connection_color(status: str) -> str:
        inactive = status in (
            ConnectionStatus.DISCONNECTED.value,
            "Отключена",
            "Не подключён",
        ) or status.startswith("Не подключ")
        return MUTED if inactive else OK_COLOR

    @staticmethod
    def _state_color(state: str) -> str:
        if state == StreamState.ANALYSIS.value:
            return ACCENT
        if state.startswith("Поток включ"):
            return OK_COLOR
        return MUTED

    def set_row(self, row: int, connection: str, state: str) -> None:
        connection_item = self.item(row, 1)
        state_item = self.item(row, 2)
        if connection_item is None or state_item is None:
            return
        connection_item.setText(connection)
        connection_item.setForeground(QColor(self._connection_color(connection)))
        state_item.setText(state)
        state_item.setForeground(QColor(self._state_color(state)))

    def set_equipment_name(self, row: int, name: str) -> None:
        item = self.item(row, 0)
        if item is not None:
            item.setText(name)


# ---------------------------------------------------------------------------
# Таблица дефектов
# ---------------------------------------------------------------------------
DEFECTS = [d.label for d in DefectType]


class DefectTable(QTableWidget):
    defectToggled = Signal(str, bool)

    def __init__(self, allow_toggles: bool = False, parent=None) -> None:
        columns = 5 if allow_toggles else 4
        super().__init__(len(DEFECTS), columns, parent)
        self._allow_toggles = allow_toggles
        self.defect_checks: dict[str, QCheckBox] = {}

        headers = ["Дефект"]
        if allow_toggles:
            headers.append("✓")
        headers.extend(["Кол-во", "Время", "Процент, %"])
        self.setHorizontalHeaderLabels(headers)
        self.setObjectName("ResultsTable")
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(0)

        header = self.horizontalHeader()
        if allow_toggles:
            # В таблицах по камерам все столбцы одинаковой ширины.
            for column in range(columns):
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        else:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            for column in range(1, columns):
                header.setSectionResizeMode(
                    column, QHeaderView.ResizeMode.ResizeToContents
                )
        header.setHighlightSections(False)

        vertical = self.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical.setMinimumSectionSize(em(1.4))
        vertical.setDefaultSectionSize(em(1.8))

        for row, defect in enumerate(DEFECTS):
            self.setItem(row, 0, QTableWidgetItem(defect))
            first_value_column = 1
            if allow_toggles:
                self.setCellWidget(row, 1, self._make_toggle(defect))
                first_value_column = 2
            for column in range(first_value_column, columns):
                item = QTableWidgetItem("0")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(row, column, item)

    def _make_toggle(self, defect: str) -> QWidget:
        box = QCheckBox()
        box.setChecked(True)
        box.setToolTip(f"Обрабатывать дефект «{defect}»")
        box.toggled.connect(
            lambda checked, name=defect: self.defectToggled.emit(name, checked)
        )
        self.defect_checks[defect] = box

        holder = QWidget()
        holder.setObjectName("TableCell")
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(1)
        layout.addWidget(box)
        layout.addStretch(1)
        return holder

    def is_defect_enabled(self, defect: str) -> bool:
        box = self.defect_checks.get(defect)
        return True if box is None else box.isChecked()

    def enabled_defects(self) -> set[str]:
        return {
            defect
            for defect, box in self.defect_checks.items()
            if box.isChecked()
        }

    def set_defect_stats(self, defect: str, count: int, elapsed_ms: float, percent: float) -> None:
        try:
            row = DEFECTS.index(defect)
        except ValueError:
            return
        first = 2 if self._allow_toggles else 1
        values = (str(count), f"{elapsed_ms:.1f} ms", f"{percent:.1f}")
        for offset, value in enumerate(values):
            item = self.item(row, first + offset)
            if item is not None:
                item.setText(value)


class GeneralResultsTable(QTableWidget):
    """Сводные показатели инспекции в виде таблицы."""

    ROWS = [
        ("Общее кол-во крышек", "0"),
        ("Кол-во ОК", "0"),
        ("Кол-во NG", "0"),
        ("Неполные наборы", "0"),
        ("Процент ОК, %", "0"),
        ("Процент NG, %", "0"),
        ("Общее время", ""),
    ]

    def __init__(self, parent=None) -> None:
        super().__init__(len(self.ROWS), 2, parent)
        self.setHorizontalHeaderLabels(["Показатель", "Значение"])
        self.setObjectName("ResultsTable")
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(0)

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setHighlightSections(False)

        vertical = self.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical.setMinimumSectionSize(em(1.4))
        vertical.setDefaultSectionSize(em(1.8))

        for row, (name, value) in enumerate(self.ROWS):
            self.setItem(row, 0, QTableWidgetItem(name))
            item = QTableWidgetItem(value)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 1, item)

    def set_value(self, row: int, value: str) -> None:
        item = self.item(row, 1)
        if item is not None:
            item.setText(value)


# ---------------------------------------------------------------------------
# Результаты инспекции для одной области (общие / камера)
# ---------------------------------------------------------------------------
class ResultsView(QWidget):
    def __init__(
        self,
        scope: str,
        allow_defect_toggles: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(em(0.2), em(0.2), em(0.2), em(0.2))
        layout.setSpacing(em(0.6))

        self.general_table = GeneralResultsTable()
        self.defect_table = DefectTable(allow_toggles=allow_defect_toggles)
        layout.addWidget(self.general_table, 1)
        layout.addWidget(self.defect_table, 1)


# ---------------------------------------------------------------------------
# Управление инспекцией
# ---------------------------------------------------------------------------
class AssignmentsPanel(QWidget):
    startAll = Signal()
    stopAll = Signal()
    analysisAllOn = Signal()
    analysisAllOff = Signal()
    selectionChanged = Signal()
    outputChanged = Signal(int, str)

    def __init__(self, cameras: list[str], parent=None) -> None:
        super().__init__(parent)
        self._streams_on = False
        self._analysis_on = False
        self.recipe_combos: list[QComboBox] = []
        self.detector_combos: list[QComboBox] = []
        self.camera_setting_combos: list[QComboBox] = []
        self.output_combos: list[QComboBox] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.35))

        buttons = QHBoxLayout()
        buttons.setSpacing(em(0.3))
        self.stream_button = button("Запустить потоки")
        self.analysis_button = button("Включить анализ")
        for control in (self.stream_button, self.analysis_button):
            control.setFixedHeight(em(1.7))
            control.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
            )
        buttons.addWidget(self.stream_button, 1)
        buttons.addWidget(self.analysis_button, 1)
        layout.addLayout(buttons)

        self.stream_button.clicked.connect(self._toggle_streams)
        self.analysis_button.clicked.connect(self._toggle_analysis)

        self.table = QTableWidget(len(cameras), 5)
        self.table.setObjectName("AssignmentsTable")
        self.table.setHorizontalHeaderLabels(
            ["Камеры", "Рецепт", "Настройки детектора", "Настройки камеры", "Что выводить"]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.table.setMinimumHeight(0)

        header = self.table.horizontalHeader()
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        header.setHighlightSections(False)

        vertical = self.table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vertical.setMinimumSectionSize(em(2.4))
        vertical.setDefaultSectionSize(em(2.4))
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        for row, camera in enumerate(cameras):
            camera_item = QTableWidgetItem(camera)
            camera_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            self.table.setItem(row, 0, camera_item)

            recipe_box = self._make_combo_cell()
            recipe_box.currentIndexChanged.connect(lambda _i: self.selectionChanged.emit())
            self.recipe_combos.append(recipe_box)
            self.table.setCellWidget(row, 1, self._wrap_combo(recipe_box))

            detector_box = self._make_combo_cell()
            detector_box.currentIndexChanged.connect(lambda _i: self.selectionChanged.emit())
            self.detector_combos.append(detector_box)
            self.table.setCellWidget(row, 2, self._wrap_combo(detector_box))

            camera_box = self._make_combo_cell()
            camera_box.currentIndexChanged.connect(lambda _i: self.selectionChanged.emit())
            self.camera_setting_combos.append(camera_box)
            self.table.setCellWidget(row, 3, self._wrap_combo(camera_box))

            output_box = self._make_combo(["Все", "Только OK", "Только NG"])
            output_box.currentTextChanged.connect(
                lambda mode, camera_row=row: self.outputChanged.emit(camera_row, mode)
            )
            self.output_combos.append(output_box)
            self.table.setCellWidget(row, 4, self._wrap_combo(output_box))

        layout.addWidget(self.table, 1)

    def _make_combo_cell(self) -> QComboBox:
        return self._make_combo([])

    def _make_combo(self, options: list[str]) -> QComboBox:
        box = WheelSafeComboBox()
        box.addItems(options)
        box.setMaximumHeight(em(1.9))
        return box

    def _wrap_combo(self, box: QComboBox) -> QWidget:
        holder = QWidget()
        holder.setObjectName("TableCell")
        cell = QHBoxLayout(holder)
        cell.setContentsMargins(em(0.3), em(0.1), em(0.3), em(0.1))
        cell.setSpacing(0)
        cell.addWidget(box)
        return holder

    def set_recipe_options(self, row: int, names: list[str], selected: str | None = None) -> None:
        if row < 0 or row >= len(self.recipe_combos):
            return
        box = self.recipe_combos[row]
        current = selected if selected is not None else (box.currentText() if box.count() else "")
        box.blockSignals(True)
        box.clear()
        box.addItems(names)
        if current:
            idx = box.findText(current)
            if idx >= 0:
                box.setCurrentIndex(idx)
        box.blockSignals(False)

    def set_detector_options(self, row: int, names: list[str], selected: str | None = None) -> None:
        if row < 0 or row >= len(self.detector_combos):
            return
        box = self.detector_combos[row]
        current = selected if selected is not None else (box.currentText() if box.count() else "")
        box.blockSignals(True)
        box.clear()
        box.addItems(names)
        if current:
            idx = box.findText(current)
            if idx >= 0:
                box.setCurrentIndex(idx)
        box.blockSignals(False)

    def set_camera_setting_options(self, row: int, names: list[str], selected: str | None = None) -> None:
        if row < 0 or row >= len(self.camera_setting_combos):
            return
        box = self.camera_setting_combos[row]
        current = selected if selected is not None else (box.currentText() if box.count() else "")
        box.blockSignals(True)
        box.clear()
        box.addItems(names)
        if current and box.findText(current) >= 0:
            box.setCurrentIndex(box.findText(current))
        box.blockSignals(False)

    def get_selected_recipe_name(self, row: int) -> str | None:
        if row < 0 or row >= len(self.recipe_combos):
            return None
        box = self.recipe_combos[row]
        return box.currentText() if box.count() else None

    def get_selected_detector_name(self, row: int) -> str | None:
        if row < 0 or row >= len(self.detector_combos):
            return None
        box = self.detector_combos[row]
        return box.currentText() if box.count() else None

    def get_selected_camera_setting_name(self, row: int) -> str | None:
        if row < 0 or row >= len(self.camera_setting_combos):
            return None
        box = self.camera_setting_combos[row]
        return box.currentText() if box.count() else None

    def get_selected_output_mode(self, row: int) -> str:
        if row < 0 or row >= len(self.output_combos):
            return "Все"
        box = self.output_combos[row]
        return box.currentText() if box.count() else "Все"

    def _toggle_streams(self) -> None:
        if self._streams_on:
            self.stopAll.emit()
        else:
            self.startAll.emit()

    def _toggle_analysis(self) -> None:
        if self._analysis_on:
            self.analysisAllOff.emit()
        else:
            self.analysisAllOn.emit()

    def update_inspection_controls(
        self,
        *,
        total: int,
        connected: int,
        streaming: int,
        analysis_on: int,
    ) -> None:
        """Обновляет подписи и доступность общих кнопок управления."""
        startable = max(0, connected - streaming)
        analyzable = max(0, streaming - analysis_on)
        all_streams = connected > 0 and streaming >= connected
        all_analysis = streaming > 0 and analyzable == 0
        self._streams_on = all_streams
        self._analysis_on = all_analysis

        if all_streams:
            self.stream_button.setText("Остановить все потоки")
        else:
            self.stream_button.setText(
                f"Запустить потоки: {startable}/{total}"
            )
        self.stream_button.setObjectName("MutedButton" if all_streams else "")
        stream_enabled = (
            not all_analysis if all_streams else startable > 0
        )
        self.stream_button.setEnabled(stream_enabled)
        if not stream_enabled:
            hint = (
                "Сначала выключите анализ у всех камер"
                if all_streams
                else "Нет доступных камер для запуска потока"
            )
            self.stream_button.setToolTip(hint)
        else:
            self.stream_button.setToolTip("")
        restyle(self.stream_button)

        if all_analysis:
            self.analysis_button.setText("Выключить анализ у всех")
        else:
            self.analysis_button.setText(
                f"Включить анализ: {analyzable}/{total}"
            )
        self.analysis_button.setObjectName("MutedButton" if all_analysis else "")
        self.analysis_button.setEnabled(streaming > 0)
        if streaming <= 0:
            self.analysis_button.setToolTip(
                "Нет камер с включённым получением потока"
            )
        else:
            self.analysis_button.setToolTip("")
        restyle(self.analysis_button)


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

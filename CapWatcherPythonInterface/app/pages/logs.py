"""Страница просмотра, поиска и фильтрации файлов системных логов."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path

from PySide6.QtCore import QDate, QPointF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QValidator,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCalendarWidget,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import logging_service
from ..theme import ACCENT, ACCENT_LIGHT, BORDER, NG_COLOR, SURFACE, TEXT, TEXT_SECONDARY, WARNING
from ..theme import em

logger = logging.getLogger("CapWatcher.LogViewer")

LEVEL_LABELS = {
    "DEBUG": "Отладка",
    "INFO": "Информация",
    "WARNING": "Предупреждение",
    "ERROR": "Ошибка",
    "CRITICAL": "Критическая ошибка",
}
LEVEL_ORDER = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
LOG_LINE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:[.,]\d+)?)\s+\|\s+(\w+)\s+\|\s+(.*)$")
SIMPLE_LINE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s+-\s+(\w+)\s+-\s+(.*)$")
PANEL_STYLE = f"background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;"
TITLE_STYLE = f"font-size: 14px; font-weight: 700; color: {ACCENT}; border: none; background: transparent;"
INFO_STYLE = f"font-size: 12px; color: {TEXT}; border: none; background: transparent;"
LABEL_STYLE = f"font-size: 12px; color: {TEXT_SECONDARY}; border: none; background: transparent;"


@dataclass
class LogEntry:
    level: str
    timestamp: datetime
    datetime_text: str
    logger_name: str
    shift: str
    process: str
    thread: str
    location: str
    message: str
    is_traceback: bool = False


def _parse_timestamp(value: str) -> datetime | None:
    value = value.strip().replace(",", ".")
    for pattern in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, pattern)
        except ValueError:
            continue
    return None


def _display_time(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]


def _entry_from_line(line: str) -> LogEntry | None:
    match = LOG_LINE_RE.match(line)
    if match:
        timestamp = _parse_timestamp(match.group(1))
        if timestamp is None:
            return None
        level = match.group(2).strip().upper()
        fields = match.group(3).split(" | ", 4)
        process = thread = location = ""
        message = ""
        if len(fields) >= 5:
            # Ранний формат содержал отдельный threadName до process/thread.
            process_thread = fields[2]
            if "/" in process_thread:
                process, thread = process_thread.split("/", 1)
            else:
                thread = process_thread
            location, message = fields[3], fields[4]
        elif len(fields) == 4:
            process_thread = fields[1]
            if "/" in process_thread:
                process, thread = process_thread.split("/", 1)
            else:
                thread = process_thread
            location, message = fields[2], fields[3]
        elif len(fields) >= 3:
            message = " | ".join(fields[2:])
        return LogEntry(
            level, timestamp, _display_time(timestamp), fields[0].strip(), "—",
            process.strip(), thread.strip(), location.strip(), message.strip(),
        )

    simple = SIMPLE_LINE_RE.match(line)
    if simple:
        timestamp = _parse_timestamp(simple.group(1))
        if timestamp is None:
            return None
        return LogEntry(
            simple.group(2).upper(), timestamp, _display_time(timestamp),
            "", "—", "", "", "", simple.group(3).strip(),
        )
    return None


def parse_log_file(path: Path) -> list[LogEntry]:
    entries: list[LogEntry] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as stream:
            for raw in stream:
                line = raw.rstrip("\r\n")
                if not line.strip():
                    continue
                entry = _entry_from_line(line)
                if entry is not None:
                    entries.append(entry)
                    continue
                if line.lstrip().startswith("Traceback") and entries:
                    previous = entries[-1]
                    trace = LogEntry(
                        previous.level, previous.timestamp, previous.datetime_text,
                        previous.logger_name, previous.shift, previous.process,
                        previous.thread, previous.location, line, is_traceback=True,
                    )
                    entries.append(trace)
                elif entries:
                    entries[-1].message += "\n" + line
    except OSError:
        logger.exception("Не удалось прочитать файл лога %s", path)
    return entries


def _log_file_date(path: Path) -> datetime:
    match = re.search(r"\.(\d{4}-\d{2}-\d{2})$", path.name)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y-%m-%d")
        except ValueError:
            pass
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return datetime.now()


def get_available_logs() -> list[tuple[str, str]]:
    directory = logging_service.LOG_DIRECTORY
    if not directory.exists():
        return []
    files = [
        path for path in directory.iterdir()
        if path.is_file() and (path.name == logging_service.LOG_FILE.name
                               or path.name.startswith(logging_service.LOG_FILE.name + "."))
    ]
    files.sort(key=_log_file_date, reverse=True)
    return [
        (path.name, _log_file_date(path).strftime("%d-%m-%Y"))
        for path in files
    ]


def filter_entries(
    entries: list[LogEntry], *, time_from: str, time_to: str,
    logger_name: str, shift: str, level: str, process: str, thread: str, module: str,
) -> list[LogEntry]:
    def parse_time(value: str) -> time | None:
        try:
            return datetime.strptime(value.strip(), "%H:%M:%S").time()
        except ValueError:
            return None

    lower, upper = parse_time(time_from), parse_time(time_to)
    terms = [value.strip().casefold() for value in (logger_name, process, thread, module)]
    result = []
    for entry in entries:
        event_time = entry.timestamp.time()
        if lower is not None and event_time < lower:
            continue
        if upper is not None and event_time.replace(microsecond=0) > upper:
            continue
        if level and level != "Все уровни" and entry.level != level:
            continue
        if shift == "Без смены" and entry.shift != "—":
            continue
        values = (entry.logger_name, entry.process, entry.thread, entry.location)
        if any(term and term not in value.casefold() for term, value in zip(terms, values)):
            continue
        result.append(entry)
    return result


_ICON_CACHE: dict[str, QIcon] = {}


def level_icon(level: str) -> QIcon:
    level = level.strip().upper()
    if level in _ICON_CACHE:
        return _ICON_CACHE[level]
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if level == "WARNING":
        painter.setPen(QPen(QColor(WARNING).darker(120), 1))
        painter.setBrush(QColor(WARNING))
        painter.drawPolygon(QPolygonF([QPointF(8, 1.5), QPointF(14.5, 13.5), QPointF(1.5, 13.5)]))
        painter.setPen(QPen(QColor("#000000"), 2))
        painter.drawLine(8, 5, 8, 9)
        painter.drawPoint(8, 12)
    else:
        colors = {
            "DEBUG": "#8A8A8A",
            "INFO": ACCENT,
            "ERROR": NG_COLOR,
            "CRITICAL": QColor(NG_COLOR).darker(150).name(),
        }
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.get(level, ACCENT)))
        painter.drawEllipse(1, 1, 14, 14)
        painter.setPen(QPen(QColor("#FFFFFF"), 2))
        if level == "DEBUG":
            painter.drawPoint(8, 8)
        elif level == "INFO":
            painter.drawLine(8, 7, 8, 12)
            painter.drawPoint(8, 4)
        else:
            painter.drawLine(5, 5, 11, 11)
            painter.drawLine(11, 5, 5, 11)
    painter.end()
    icon = QIcon(pixmap)
    _ICON_CACHE[level] = icon
    return icon


class CalendarDateField(QWidget):
    dateChanged = Signal(QDate)

    def __init__(self, value: QDate, parent=None) -> None:
        super().__init__(parent)
        self._date = value
        self._popup = None
        self._calendar = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self._container = QWidget()
        self._container.setFixedHeight(29)
        self._container.setCursor(Qt.CursorShape.PointingHandCursor)
        self._container.setStyleSheet(
            f"background:{SURFACE}; border:1px solid {BORDER}; border-radius:6px;"
        )
        inner = QHBoxLayout(self._container)
        inner.setContentsMargins(10, 0, 4, 0)
        self._label = QLabel(value.toString("dd-MM-yyyy"))
        self._label.setStyleSheet("background:transparent; border:none;")
        inner.addWidget(self._label, 1)
        self._button = QPushButton("▼")
        self._button.setFixedSize(22, 27)
        self._button.setStyleSheet("background:transparent; border:none;")
        self._button.clicked.connect(self._toggle)
        inner.addWidget(self._button)
        self._container.mousePressEvent = lambda _event: self._toggle()
        row.addWidget(self._container)
        self.setFixedHeight(29)

    def _toggle(self) -> None:
        if self._popup is None:
            from PySide6.QtWidgets import QCalendarWidget
            from PySide6.QtWidgets import QVBoxLayout
            self._popup = QWidget(self, Qt.WindowType.Popup)
            self._calendar = QCalendarWidget(self._popup)
            self._calendar.setMinimumDate(QDate(2000, 1, 1))
            self._calendar.setMaximumDate(QDate(2100, 12, 31))
            layout = QVBoxLayout(self._popup)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(self._calendar)
            self._calendar.clicked.connect(self._set_date)
        if self._popup.isVisible():
            self._popup.hide()
            return
        self._calendar.setSelectedDate(self._date)
        self._popup.move(self.mapToGlobal(self.rect().bottomLeft()))
        self._popup.show()

    def _set_date(self, value: QDate) -> None:
        self._date = value
        self._label.setText(value.toString("dd-MM-yyyy"))
        self.dateChanged.emit(value)
        self._popup.hide()

    def date(self) -> QDate:
        return self._date

    def set_date(self, value: QDate) -> None:
        self._date = value
        self._label.setText(value.toString("dd-MM-yyyy"))


class LogDateRangeWidget(QWidget):
    rangeChanged = Signal(QDate, QDate)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(em(0.35))
        row.addWidget(QLabel("с"))
        self.date_from = CalendarDateField(QDate.currentDate().addDays(-7))
        self.date_from.dateChanged.connect(self._on_from)
        row.addWidget(self.date_from)
        row.addWidget(QLabel("по"))
        self.date_to = CalendarDateField(QDate.currentDate())
        self.date_to.dateChanged.connect(self._on_to)
        row.addWidget(self.date_to)

    def _on_from(self, value: QDate) -> None:
        if self.date_to.date() < value:
            self.date_to.set_date(value)
        self.rangeChanged.emit(self.date_from.date(), self.date_to.date())

    def _on_to(self, value: QDate) -> None:
        if self.date_from.date() > value:
            self.date_from.set_date(value)
        self.rangeChanged.emit(self.date_from.date(), self.date_to.date())


class TimeRangeValidator(QValidator):
    def validate(self, text: str, position: int):
        for section, limit in zip(text.split(":"), (23, 59, 59)):
            value = section.replace(" ", "")
            if value and (not value.isdigit() or int(value) > limit):
                return QValidator.State.Invalid, position
        return QValidator.State.Acceptable, position


class LogsTable(QTableWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(0, 1, parent)
        self.horizontalHeader().hide()
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setShowGrid(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(36)
        self.setStyleSheet(f"""
            QTableWidget {{ background:{SURFACE}; color:{TEXT}; border:1px solid {BORDER};
                border-radius:10px; gridline-color:transparent;
                selection-background-color:{ACCENT_LIGHT}; outline:none; }}
            QTableWidget::item {{ border:none; border-bottom:1px solid {BORDER}; padding:0 10px; }}
            QTableWidget::item:selected, QTableWidget::item:hover {{ background:{ACCENT_LIGHT}; }}
        """)

    def add_log(self, date_text: str, filename: str) -> None:
        row = self.rowCount()
        self.insertRow(row)
        item = QTableWidgetItem(date_text)
        item.setData(Qt.ItemDataRole.UserRole, filename)
        item.setToolTip(f"Файл: {filename}")
        self.setItem(row, 0, item)

    def selected_filename(self) -> str | None:
        rows = self.selectionModel().selectedRows()
        return self.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None


class LogEventsTable(QTableWidget):
    HEADERS = ["", "Дата и время", "Логгер", "Смена", "Процесс", "Поток", "Модуль:строка", "Сообщение"]

    def __init__(self, parent=None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self._entries: list[LogEntry] = []
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setShowGrid(False)
        self.setWordWrap(False)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for col, width in enumerate((34, 160, 150, 90, 100, 120, 160)):
            self.setColumnWidth(col, width)
        header.setSectionResizeMode(len(self.HEADERS) - 1, QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(28)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.setStyleSheet(f"""
            QTableWidget {{ background:{SURFACE}; color:{TEXT}; border:1px solid {BORDER};
                border-radius:10px; gridline-color:transparent; selection-background-color:{ACCENT_LIGHT};
                font-size:12px; outline:none; }}
            QTableWidget::item {{ border:none; border-bottom:1px solid {BORDER}; padding:2px 6px; }}
            QTableWidget::item:selected {{ background:{ACCENT_LIGHT}; }}
            QHeaderView::section {{ background:{ACCENT}; color:white; padding:5px; border:none; font-weight:600; }}
        """)

    def set_entries(self, entries: list[LogEntry]) -> None:
        self._entries = list(entries)
        self.setUpdatesEnabled(False)
        try:
            self.setRowCount(len(entries))
            for row, entry in enumerate(entries):
                icon = QTableWidgetItem()
                icon.setIcon(level_icon(entry.level))
                icon.setToolTip(LEVEL_LABELS.get(entry.level, entry.level))
                icon.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(row, 0, icon)
                values = (
                    entry.datetime_text, entry.logger_name, entry.shift,
                    entry.process, entry.thread, entry.location,
                    entry.message.replace("\n", "  ⏎  "),
                )
                for column, value in enumerate(values, start=1):
                    item = QTableWidgetItem(value)
                    if column == 1:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if column == len(self.HEADERS) - 1:
                        item.setToolTip(entry.message)
                        if entry.is_traceback:
                            font = item.font()
                            font.setItalic(True)
                            item.setFont(font)
                            item.setForeground(QColor(TEXT_SECONDARY))
                    self.setItem(row, column, item)
        finally:
            self.setUpdatesEnabled(True)

    def clear_events(self) -> None:
        self._entries = []
        self.setRowCount(0)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selected()
            return
        super().keyPressEvent(event)

    def _show_context_menu(self, position) -> None:
        if not self.selectedItems():
            return
        menu = QMenu(self)
        action = menu.addAction("Копировать")
        action.triggered.connect(self.copy_selected)
        menu.exec(self.viewport().mapToGlobal(position))

    def _entry_text(self, entry: LogEntry) -> str:
        return (f"{entry.datetime_text} - {entry.level} - {entry.logger_name} - "
                f"{entry.shift} - {entry.process}/{entry.thread} - "
                f"{entry.location} - {entry.message}")

    def copy_selected(self) -> None:
        rows = sorted({item.row() for item in self.selectedItems()})
        QApplication.clipboard().setText("\n".join(
            self._entry_text(self._entries[row]) for row in rows if row < len(self._entries)
        ))

    def cell_full_text(self, row: int, column: int) -> str | None:
        if not 0 <= row < len(self._entries):
            return None
        entry = self._entries[row]
        values = (entry.level, entry.datetime_text, entry.logger_name, entry.shift,
                  entry.process, entry.thread, entry.location, entry.message)
        return values[column] if column < len(values) else None


class LevelLegendWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        title = QLabel("Легенда событий")
        title.setStyleSheet(TITLE_STYLE)
        layout.addWidget(title)
        for level in LEVEL_ORDER:
            row = QHBoxLayout()
            icon = QLabel()
            icon.setFixedSize(16, 16)
            icon.setPixmap(level_icon(level).pixmap(16, 16))
            row.addWidget(icon)
            label = QLabel(LEVEL_LABELS[level])
            label.setStyleSheet(INFO_STYLE)
            row.addWidget(label)
            row.addStretch(1)
            layout.addLayout(row)
        layout.addStretch(1)


class CellViewerDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Просмотр ячейки")
        self.setModal(False)
        self.resize(680, 340)
        self._content = ""
        layout = QVBoxLayout(self)
        self._title = QLabel()
        self._title.setStyleSheet(TITLE_STYLE)
        layout.addWidget(self._title)
        self._text = QTextEdit()
        self._text.setReadOnly(True)
        layout.addWidget(self._text, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        copy = QPushButton("Копировать")
        close = QPushButton("Закрыть")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self._content))
        close.clicked.connect(self.close)
        buttons.addWidget(copy)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def show_content(self, title: str, content: str) -> None:
        self._title.setText(title)
        self._content = content
        self._text.setPlainText(content)
        self.show()
        self.raise_()
        self.activateWindow()


class LogsPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        self._all_logs: list[tuple[str, str]] = []
        self._current_entries: list[LogEntry] = []
        self._current_file: str | None = None
        root = QHBoxLayout(self)
        root.setContentsMargins(em(0.9), em(0.9), em(0.9), em(0.9))
        root.setSpacing(em(0.9))
        self._build_ui(root)
        self._scan_logs()

    def _panel(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        panel = QWidget()
        panel.setStyleSheet(PANEL_STYLE)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(em(0.9), em(0.75), em(0.9), em(0.75))
        layout.setSpacing(em(0.5))
        label = QLabel(title)
        label.setStyleSheet(TITLE_STYLE)
        layout.addWidget(label)
        return panel, layout

    def _build_ui(self, root: QHBoxLayout) -> None:
        left, left_layout = self._panel("Журналы событий")
        left_layout.itemAt(0).widget().setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_range = LogDateRangeWidget()
        self.date_range.rangeChanged.connect(self._on_date_range_changed)
        left_layout.addWidget(self.date_range)
        self.logs_table = LogsTable()
        self.logs_table.itemSelectionChanged.connect(self._on_file_selected)
        left_layout.addWidget(self.logs_table, 1)
        root.addWidget(left, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(em(0.9))
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(em(0.9))
        info, info_layout = self._panel("Информация о журнале")
        self.info_name = QLabel("Файл не выбран")
        self.info_name.setStyleSheet(INFO_STYLE)
        self.info_name.setWordWrap(True)
        info_layout.addWidget(self.info_name)
        self.info_path = QLabel("Путь: —")
        self.info_size = QLabel("Размер: —")
        self.info_modified = QLabel("Изменён: —")
        for label in (self.info_path, self.info_size, self.info_modified):
            label.setStyleSheet(INFO_STYLE)
            label.setWordWrap(True)
            info_layout.addWidget(label)
        self.info_total = QLabel("Всего событий: —")
        self.info_total.setStyleSheet(INFO_STYLE)
        info_layout.addWidget(self.info_total)
        self.level_counts: dict[str, QLabel] = {}
        for level in LEVEL_ORDER:
            row = QHBoxLayout()
            icon = QLabel()
            icon.setFixedSize(16, 16)
            icon.setPixmap(level_icon(level).pixmap(16, 16))
            row.addWidget(icon)
            text = QLabel(f"{LEVEL_LABELS[level]}: 0")
            text.setStyleSheet(INFO_STYLE)
            row.addWidget(text)
            row.addStretch(1)
            info_layout.addLayout(row)
            self.level_counts[level] = text
        info_layout.addStretch(1)
        top.addWidget(info, 3)

        filters, filters_layout = self._panel("Фильтры")
        self.time_from = self._time_field("00:00:00")
        self.time_to = self._time_field("23:59:59")
        time_row = QHBoxLayout()
        time_row.addWidget(self._filter_label("Фильтр по времени"))
        time_row.addWidget(QLabel("с"))
        time_row.addWidget(self.time_from)
        time_row.addWidget(QLabel("по"))
        time_row.addWidget(self.time_to)
        filters_layout.addLayout(time_row)
        self.logger_filter = self._text_field()
        self.shift_filter = self._combo(["Все смены", "Без смены"])
        self.shift_filter.setToolTip(
            "В CapWatcher расписание смен не настроено; записи пока помечаются «—»."
        )
        self.level_filter = self._combo(["Все уровни", *LEVEL_ORDER])
        self.process_filter = self._text_field()
        self.thread_filter = self._text_field()
        self.module_filter = self._text_field()
        fields = (
            ("Фильтр по логгеру", self.logger_filter),
            ("Фильтр по смене", self.shift_filter),
            ("Фильтр по уровню", self.level_filter),
            ("Фильтр по процессу", self.process_filter),
            ("Фильтр по потоку", self.thread_filter),
            ("Фильтр по модулю", self.module_filter),
        )
        for title, field in fields:
            row = QHBoxLayout()
            row.addWidget(self._filter_label(title))
            row.addWidget(field)
            row.addStretch(1)
            filters_layout.addLayout(row)
        filters_layout.addStretch(1)
        top.addWidget(filters, 4)

        legend = QWidget()
        legend.setStyleSheet(PANEL_STYLE)
        legend_layout = QVBoxLayout(legend)
        legend_layout.setContentsMargins(em(0.9), em(0.75), em(0.9), em(0.75))
        legend_layout.setSpacing(em(0.5))
        legend_layout.addWidget(LevelLegendWidget())
        legend_layout.addStretch(1)
        top.addWidget(legend, 2)
        right_layout.addLayout(top, 1)

        events = QWidget()
        events.setStyleSheet(PANEL_STYLE)
        events_layout = QVBoxLayout(events)
        events_layout.setContentsMargins(em(0.9), em(0.75), em(0.9), em(0.75))
        events_layout.setSpacing(em(0.5))
        title_line = QHBoxLayout()
        title = QLabel("События журнала")
        title.setStyleSheet(TITLE_STYLE)
        title_line.addWidget(title)
        title_line.addStretch(1)
        self.events_count = QLabel("")
        self.events_count.setStyleSheet(f"font-size:12px; color:{TEXT_SECONDARY};")
        title_line.addWidget(self.events_count)
        events_layout.insertLayout(0, title_line)
        self.events_table = LogEventsTable()
        self.events_table.cellClicked.connect(self._on_event_cell_clicked)
        events_layout.addWidget(self.events_table, 1)
        self.cell_viewer = CellViewerDialog(self)
        right_layout.addWidget(events, 5)
        root.addWidget(right, 4)

        for widget in (self.logger_filter, self.process_filter, self.thread_filter, self.module_filter):
            widget.textChanged.connect(self._apply_filters)
        self.shift_filter.currentIndexChanged.connect(self._apply_filters)
        self.level_filter.currentIndexChanged.connect(self._apply_filters)
        self.time_from.textChanged.connect(self._apply_filters)
        self.time_to.textChanged.connect(self._apply_filters)

    def _filter_label(self, value: str) -> QLabel:
        label = QLabel(value)
        label.setFixedWidth(em(9.2))
        label.setStyleSheet(LABEL_STYLE)
        return label

    @staticmethod
    def _time_field(value: str) -> QLineEdit:
        field = QLineEdit(value)
        field.setInputMask("00:00:00")
        field.setValidator(TimeRangeValidator(field))
        field.setFixedWidth(em(5.8))
        field.setFixedHeight(em(1.8))
        field.setStyleSheet(f"QLineEdit {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:6px; padding:4px 8px; }}")
        return field

    @staticmethod
    def _text_field() -> QLineEdit:
        field = QLineEdit()
        field.setFixedWidth(em(10))
        field.setFixedHeight(em(1.8))
        field.setStyleSheet(f"QLineEdit {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:6px; padding:4px 8px; }}")
        return field

    @staticmethod
    def _combo(values: list[str]) -> QComboBox:
        field = QComboBox()
        field.addItems(values)
        field.setFixedWidth(em(10))
        field.setFixedHeight(em(1.8))
        field.setStyleSheet(f"QComboBox {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:6px; padding:4px 8px; }}")
        return field

    def _scan_logs(self, keep_file: str | None = None) -> None:
        self._all_logs = get_available_logs()
        date_from, date_to = self.date_range.date_from.date(), self.date_range.date_to.date()
        self.logs_table.blockSignals(True)
        self.logs_table.setRowCount(0)
        available: list[str] = []
        for filename, date_text in self._all_logs:
            day, month, year = (int(value) for value in date_text.split("-"))
            date = QDate(year, month, day)
            if date_from <= date <= date_to:
                self.logs_table.add_log(date_text, filename)
                available.append(filename)
        chosen = keep_file if keep_file in available else (available[0] if available else None)
        if chosen is not None:
            for row in range(self.logs_table.rowCount()):
                if self.logs_table.item(row, 0).data(Qt.ItemDataRole.UserRole) == chosen:
                    self.logs_table.selectRow(row)
                    break
        self.logs_table.blockSignals(False)
        if chosen is None:
            self._clear_details()
        else:
            self._load_file(chosen)

    def _on_date_range_changed(self, _from: QDate, _to: QDate) -> None:
        self._scan_logs()

    def _on_file_selected(self) -> None:
        filename = self.logs_table.selected_filename()
        if filename:
            self._load_file(filename)
        else:
            self._clear_details()

    def _load_file(self, filename: str) -> None:
        path = logging_service.LOG_DIRECTORY / filename
        self._current_file = filename
        self._current_entries = parse_log_file(path)
        try:
            stat = path.stat()
            self.info_name.setText(f"Файл: {filename}")
            self.info_path.setText(f"Путь: {path}")
            self.info_size.setText(f"Размер: {stat.st_size / 1024:.1f} КБ")
            self.info_modified.setText(
                "Изменён: " + datetime.fromtimestamp(stat.st_mtime).strftime("%d-%m-%Y %H:%M:%S")
            )
        except OSError:
            self.info_name.setText(f"Файл: {filename}")
            self.info_path.setText(f"Путь: {path}")
            self.info_size.setText("Размер: —")
            self.info_modified.setText("Изменён: —")
        counts = {level: 0 for level in LEVEL_ORDER}
        for entry in self._current_entries:
            if not entry.is_traceback:
                counts[entry.level] = counts.get(entry.level, 0) + 1
        self.info_total.setText(f"Всего событий: {sum(counts.values())}")
        for level, label in self.level_counts.items():
            label.setText(f"{LEVEL_LABELS[level]}: {counts[level]}")
        self._reset_time_filter()
        self._apply_filters()

    def _reset_time_filter(self) -> None:
        for field, value in ((self.time_from, "00:00:00"), (self.time_to, "23:59:59")):
            field.blockSignals(True)
            field.setText(value)
            field.blockSignals(False)

    def _apply_filters(self, *_args) -> None:
        if self._current_file is None:
            return
        entries = filter_entries(
            self._current_entries,
            time_from=self.time_from.text(),
            time_to=self.time_to.text(),
            logger_name=self.logger_filter.text(),
            shift=self.shift_filter.currentText(),
            level=self.level_filter.currentText(),
            process=self.process_filter.text(),
            thread=self.thread_filter.text(),
            module=self.module_filter.text(),
        )
        self.events_table.set_entries(entries)
        self.events_count.setText(f"Показано: {len(entries)} из {len(self._current_entries)}")

    def _on_event_cell_clicked(self, row: int, column: int) -> None:
        content = self.events_table.cell_full_text(row, column)
        if content is None:
            return
        header = self.events_table.HEADERS[column] if column < len(self.events_table.HEADERS) else "Значение"
        self.cell_viewer.show_content(header or "Уровень", content)

    def _clear_details(self) -> None:
        self._current_file = None
        self._current_entries = []
        self.info_name.setText("Файл не выбран")
        self.info_path.setText("Путь: —")
        self.info_size.setText("Размер: —")
        self.info_modified.setText("Изменён: —")
        self.info_total.setText("Всего событий: —")
        for level, label in self.level_counts.items():
            label.setText(f"{LEVEL_LABELS[level]}: 0")
        self.events_count.setText("")
        self.events_table.clear_events()

    def refresh(self) -> None:
        self._scan_logs(self._current_file)

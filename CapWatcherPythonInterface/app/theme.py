"""Оформление CapWatcher: палитра и глобальная таблица стилей.

Все отступы и размеры задаются в em (от текущего шрифта), поэтому интерфейс
одинаково выглядит при любом DPI и системном масштабировании.
"""
from __future__ import annotations

from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import QApplication

# Палитра (та же, что в WinForms-макете)
PRIMARY = "#0455BF"
PRIMARY_DARK = "#033F8F"
ACCENT = "#4285F4"
SURFACE = "#F0F5FC"
ROW = "#E3EEFC"
TEXT = "#1E293B"
MUTED = "#94A3B8"
BORDER = "#C9D8EE"
WHITE = "#FFFFFF"
OK_COLOR = "#1E9E62"
NG_COLOR = "#D64545"

STYLE = """
QWidget { color: %(text)s; }
QMainWindow, QWidget#Page { background: %(surface)s; }

/* Шапка приложения */
QFrame#Header { background: %(primary)s; }
QLabel#AppTitle { color: white; font-size: 20pt; font-weight: 700; }
QLabel#AppSubtitle { color: #BFD6F5; font-size: 9pt; }
QLabel#HeaderText { color: white; font-size: 8.5pt; }
QPushButton#HeaderButton {
    background: white; color: %(primary)s; font-size: 8.5pt;
    padding: 0.2em 1.2em; border-radius: 2px;
}
QPushButton#HeaderButton:hover { background: %(row)s; }

/* Секции */
QFrame#SectionHeader { background: %(primary)s; }
QLabel#SectionTitle { color: white; font-weight: 700; font-size: 9pt; }
QFrame#SectionBody { background: white; border: 1px solid %(border)s; }
QLabel#Caption { color: %(text)s; font-weight: 600; }
QLabel#ParamLabel { color: %(text)s; font-size: 7.8pt; }
QLabel#Muted { color: %(muted)s; }
QLabel#CameraTitle { color: %(primary)s; font-weight: 700; font-size: 9pt; }

/* Кнопки */
QPushButton {
    background: %(accent)s; color: white; border: none; border-radius: 2px;
    padding: 0.25em 0.9em; font-weight: 600;
}
QPushButton:hover { background: #5A95F6; }
QPushButton:pressed { background: %(primary)s; }
QPushButton:disabled { background: %(border)s; color: %(muted)s; }
QPushButton#Secondary { background: %(row)s; color: %(primary)s; }
QPushButton#Secondary:hover { background: #D3E3F9; }
QPushButton#MutedButton { background: %(muted)s; color: white; }
QPushButton#MutedButton:hover { background: #A6B4C8; }
QPushButton#DarkButton { background: %(primary)s; color: white; }
QPushButton#TileButton {
    background: %(row)s; color: %(primary)s; font-size: 8pt;
    padding: 0.15em 0.7em;
}
QPushButton#TileButtonOn {
    background: %(accent)s; color: white; font-size: 8pt;
    padding: 0.15em 0.7em;
}
QPushButton#SmallButton { font-size: 8pt; padding: 0.2em 0.9em; }

/* Поля ввода */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {
    background: white; border: 1px solid %(border)s; border-radius: 2px;
    padding: 0.1em 0.35em; selection-background-color: %(accent)s;
}
QComboBox::drop-down { border: none; width: 1.4em; }
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button { width: 1.1em; }

/* Вкладки */
QTabWidget::pane { border: 1px solid %(border)s; background: white; }
QTabBar::tab {
    background: %(row)s; color: %(text)s; padding: 0.25em 0.8em;
    margin-right: 2px; border: 1px solid %(border)s; border-bottom: none;
}
QTabBar::tab:selected { background: white; color: %(primary)s; font-weight: 600; }

/* Таблицы */
QTableWidget {
    background: white; border: 1px solid %(border)s;
    gridline-color: %(border)s; alternate-background-color: #F7FAFE;
}
QHeaderView::section {
    background: %(row)s; color: %(text)s; border: none;
    border-right: 1px solid %(border)s; padding: 0.2em 0.4em; font-weight: 600;
}

/* Группы и карточки */
QGroupBox {
    border: 1px solid %(border)s; border-radius: 3px;
    margin-top: 0.9em; padding-top: 0.3em;
}
QGroupBox::title {
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 0.7em; padding: 0 0.3em; color: %(primary)s; font-weight: 600;
}
QFrame#CameraTile, QFrame#StageCard, QFrame#CameraSettingsCard {
    background: white; border: 1px solid %(border)s; border-radius: 3px;
}
QLabel#AspectImage { background: white; border: 1px solid #DCE6F4; }
QFrame#TopBar { background: %(surface)s; }
QLabel#ResultBig { color: %(muted)s; font-size: 18pt; font-weight: 700; }
QLabel#OkText { color: #1E9E62; font-weight: 700; }
QLabel#NgText { color: #D64545; font-weight: 700; }
QPlainTextEdit#Log { background: white; border: 1px solid %(border)s; }
QWidget#PipelineContent { background: white; }
QFrame#Separator { background: %(border)s; min-height: 1px; max-height: 1px; }
QCheckBox { spacing: 0.45em; }

/* Прокрутка */
QScrollArea { border: none; background: white; }
QScrollBar:horizontal, QScrollBar:vertical { background: %(surface)s; }
QScrollBar::handle:horizontal, QScrollBar::handle:vertical {
    background: %(border)s; border-radius: 3px; min-width: 2em; min-height: 2em;
}
QScrollBar::add-line, QScrollBar::sub-line { width: 1.6em; height: 1.6em; }
""" % {
    "primary": PRIMARY,
    "primary_dark": PRIMARY_DARK,
    "accent": ACCENT,
    "surface": SURFACE,
    "row": ROW,
    "text": TEXT,
    "muted": MUTED,
    "border": BORDER,
}


def em(k: float = 1.0) -> int:
    """Размер в em относительно шрифта приложения (масштабируется с DPI)."""
    metrics = QFontMetricsF(QApplication.font())
    return max(1, round(metrics.height() * k))


def line_height() -> int:
    """Высота строки текста в пикселях для текущего шрифта."""
    return round(QFontMetricsF(QApplication.font()).height())

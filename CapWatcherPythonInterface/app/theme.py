"""Оформление CapWatcher в стиле референсного проекта alpla.

Мягкая палитра, белые карточки со скруглениями, тонкие разделители,
акцентный синий #004BD7. Все размеры компоновки по-прежнему считаются
через em() от текущего шрифта, поэтому интерфейс масштабируется с DPI.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import QApplication

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# Палитра в духе alpla: мягкий фон, белые поверхности, slate-текст.
ACCENT = "#004BD7"
ACCENT_LIGHT = "#2563EB"
ACCENT_DARK = "#003BA8"
ACCENT_SOFT = "#EAF1FF"
PRIMARY = ACCENT
PRIMARY_DARK = ACCENT_DARK

BG = "#F5F6F9"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F1F3F7"
ROW = SURFACE_ALT
WHITE = SURFACE

TEXT = "#1F2733"
TEXT_SECONDARY = "#4A5563"
MUTED = "#8A94A6"

BORDER = "#E2E6ED"
BORDER_STRONG = "#CBD2DE"

OK_COLOR = "#16A34A"
NG_COLOR = "#DC2626"
WARNING = "#F59E0B"

_CHEVRON_DOWN = (ASSETS_DIR / "chevron-down.svg").as_posix()
_CHEVRON_UP = (ASSETS_DIR / "chevron-up.svg").as_posix()
_CHECK = (ASSETS_DIR / "check.svg").as_posix()

STYLE = f"""
QWidget {{
    font-family: 'Segoe UI';
    color: {TEXT};
}}

QMainWindow, QWidget#Root, QWidget#TabsHost, QWidget#Page {{
    background: {BG};
}}

QToolTip {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
}}

/* Шапка приложения ------------------------------------------------------ */
QFrame#Header {{
    background: {SURFACE};
    border: none;
    border-bottom: 1px solid {BORDER};
}}
QLabel#AppTitle {{
    color: {ACCENT};
    font-size: 15pt;
    font-weight: 800;
    background: transparent;
}}
QLabel#HeaderText {{
    color: {TEXT_SECONDARY};
    font-size: 8.5pt;
    background: transparent;
}}
QFrame#ProfileBox {{
    background: {SURFACE_ALT};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel#Logo {{ background: transparent; }}
QPushButton#HeaderButton {{
    background: transparent;
    color: {ACCENT};
    border: 1.5px solid {ACCENT};
    border-radius: 8px;
    padding: 4px 15px;
    font-size: 8.5pt;
    font-weight: 600;
}}
QPushButton#HeaderButton:hover {{ background: {ACCENT_SOFT}; }}
QPushButton#HeaderButton:pressed {{ background: #DCE8FF; }}

/* Карточки и панели ----------------------------------------------------- */
QFrame#Card, QFrame#JournalPanel {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#JournalPanel[hovered="true"] {{ border-color: {ACCENT_LIGHT}; }}
QFrame#CardHeader {{
    background: transparent;
    border: none;
}}
QFrame#TopBar {{
    background: {SURFACE_ALT};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame#Separator {{
    background: {BORDER};
    border: none;
    min-height: 1px;
    max-height: 1px;
}}
QFrame#CameraTile, QFrame#StageCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame#CameraTile[hovered="true"] {{ border-color: {ACCENT_LIGHT}; }}
QFrame#CameraTile[expanded="true"] {{ border: 2px solid {ACCENT}; }}
QFrame#SectionBody {{
    background: transparent;
    border: none;
}}

/* Типографика ----------------------------------------------------------- */
QLabel#SectionTitle {{
    color: {ACCENT};
    font-size: 10pt;
    font-weight: 700;
    background: transparent;
}}
QLabel#Caption {{
    color: {TEXT_SECONDARY};
    font-weight: 600;
    background: transparent;
}}
QLabel#ParamLabel {{
    color: {TEXT_SECONDARY};
    font-size: 8pt;
    background: transparent;
}}
QLabel#Muted {{
    color: {MUTED};
    background: transparent;
}}
QLabel#CameraTitle {{
    color: {ACCENT};
    font-weight: 700;
    background: transparent;
}}
QLabel#ResultBig {{
    color: {MUTED};
    font-size: 16pt;
    font-weight: 700;
    background: transparent;
}}
QLabel#OkText {{ color: {OK_COLOR}; font-weight: 700; background: transparent; }}
QLabel#NgText {{ color: {NG_COLOR}; font-weight: 700; background: transparent; }}

/* Кнопки ---------------------------------------------------------------- */
QPushButton {{
    background-color: {ACCENT};
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 5px 16px;
    font-size: 9pt;
    font-weight: 600;
}}
QPushButton:hover {{ background-color: {ACCENT_LIGHT}; }}
QPushButton:pressed {{ background-color: {ACCENT_DARK}; }}
QPushButton:disabled {{ background-color: {BORDER}; color: {MUTED}; }}
QPushButton#Secondary:disabled,
QPushButton#MutedButton:disabled,
QPushButton#DarkButton:disabled,
QPushButton#TileButton:disabled,
QPushButton#TileButtonOn:disabled {{
    background-color: {BORDER};
    color: {MUTED};
    border: 1px solid {BORDER_STRONG};
}}

QPushButton#Secondary {{
    background-color: transparent;
    color: {ACCENT};
    border: 1.5px solid {ACCENT};
    padding: 4px 15px;
}}
QPushButton#Secondary:hover {{ background-color: {ACCENT_SOFT}; }}
QPushButton#Secondary:pressed {{ background-color: #DCE8FF; }}

QPushButton#MutedButton {{
    background-color: {SURFACE_ALT};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER};
}}
QPushButton#MutedButton:hover {{
    background-color: #E8ECF3;
    border-color: {BORDER_STRONG};
}}
QPushButton#MutedButton:pressed {{ background-color: #DFE5EE; }}

QPushButton#DarkButton {{
    background-color: {ACCENT_DARK};
}}
QPushButton#DarkButton:hover {{ background-color: {ACCENT}; }}
QPushButton#DarkButton:pressed {{ background-color: #002E86; }}

QPushButton#DefectSelectButton {{
    background-color: {SURFACE};
    color: {ACCENT};
    border: 3px solid {ACCENT};
    border-radius: 10px;
    padding: 6px 14px;
    font-size: 13pt;
    font-weight: 700;
}}
QPushButton#DefectSelectButton:hover {{
    background-color: {ACCENT_SOFT};
    border-color: {ACCENT_LIGHT};
    color: {ACCENT_LIGHT};
}}
QPushButton#DefectSelectButton:pressed {{
    background-color: #DCE8FF;
    border-color: {ACCENT_DARK};
}}

QPushButton#TileButton {{
    background-color: {SURFACE};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 3px 10px;
    font-size: 8pt;
    font-weight: 500;
}}
QPushButton#TileButton:hover {{
    color: {ACCENT};
    border-color: {ACCENT_LIGHT};
}}
QPushButton#TileButtonOn {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border: 1px solid #B8CCFF;
    border-radius: 7px;
    padding: 3px 10px;
    font-size: 8pt;
    font-weight: 600;
}}
QPushButton#TileButtonOn:hover {{ background-color: #DDE9FF; }}
QPushButton#SmallButton {{ padding: 3px 10px; font-size: 8pt; }}

/* Вкладки --------------------------------------------------------------- */
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabWidget::tab-bar {{ alignment: left; }}
QTabBar {{
    background: transparent;
    qproperty-drawBase: 0;
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_SECONDARY};
    padding: 8px 18px;
    font-size: 9pt;
    font-weight: 500;
    border: none;
    border-bottom: 2px solid transparent;
    margin-right: 4px;
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
    font-weight: 700;
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT};
    border-bottom: 2px solid {BORDER_STRONG};
}}
QTabWidget#CompactTabs QTabBar::tab {{
    padding: 7px 12px;
    font-size: 8.5pt;
    margin-right: 2px;
}}
QTabWidget#DenseTabs QTabBar::tab {{
    padding: 6px 8px;
    font-size: 8pt;
    margin-right: 2px;
}}

/* Поля ввода ------------------------------------------------------------ */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 9pt;
    color: {TEXT};
    selection-background-color: {ACCENT};
    selection-color: #FFFFFF;
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: {BORDER_STRONG};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QLineEdit:read-only, QLineEdit[readOnly="true"] {{
    background: {SURFACE_ALT};
    color: {TEXT_SECONDARY};
}}
QComboBox:disabled, QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    background: #ECEFF4;
    color: #9AA5B5;
    border: 1px dashed #C9D2DF;
}}
QComboBox:disabled::drop-down {{
    background: transparent;
}}

QComboBox {{
    padding-right: 28px;
    min-height: 16px;
}}
QComboBox#WhiteCombo {{
    background: {SURFACE};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border: none;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{_CHEVRON_DOWN}");
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 4px;
    selection-background-color: {ACCENT};
    selection-color: #FFFFFF;
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 10px;
    border-radius: 6px;
    margin: 2px 0;
    min-height: 20px;
}}
QComboBox QAbstractItemView::item:hover {{
    background-color: {ACCENT_SOFT};
    color: {TEXT};
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {ACCENT};
    color: #FFFFFF;
}}

QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border: none;
    border-left: 1px solid {BORDER};
    border-top-right-radius: 8px;
    background: transparent;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border: none;
    border-left: 1px solid {BORDER};
    border-bottom-right-radius: 8px;
    background: transparent;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background: {ACCENT_SOFT};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url("{_CHEVRON_UP}");
    width: 8px;
    height: 8px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url("{_CHEVRON_DOWN}");
    width: 8px;
    height: 8px;
}}

/* Чекбоксы -------------------------------------------------------------- */
QCheckBox {{
    font-size: 9pt;
    spacing: 8px;
    color: {TEXT};
    background: transparent;
}}
QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border: 1.5px solid {BORDER_STRONG};
    border-radius: 5px;
    background: {SURFACE};
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT_LIGHT}; }}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    image: url("{_CHECK}");
}}

/* Таблицы --------------------------------------------------------------- */
QTableWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    gridline-color: transparent;
    alternate-background-color: #F8FAFD;
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
    font-size: 8.5pt;
}}
QTableWidget::item {{
    padding: 3px 8px;
    border: none;
    border-bottom: 1px solid #EEF1F6;
}}
QTableWidget::item:selected {{
    background: {ACCENT_SOFT};
    color: {TEXT};
}}
QHeaderView::section {{
    background: {SURFACE_ALT};
    color: {TEXT_SECONDARY};
    border: none;
    border-bottom: 1px solid {BORDER};
    border-right: 1px solid {BORDER};
    padding: 5px 8px;
    font-weight: 600;
    font-size: 8.5pt;
}}
QTableCornerButton::section {{
    background: {SURFACE_ALT};
    border: none;
}}
QWidget#TableCell {{
    background: transparent;
}}
QTableWidget#StatusTable, QTableWidget#ResultsTable {{
    font-size: 8pt;
}}
QTableWidget#StatusTable, QTableWidget#ResultsTable,
QTableWidget#AssignmentsTable, QTableWidget#ParametersTable {{
    gridline-color: {BORDER};
}}
QTableWidget#StatusTable::item, QTableWidget#ResultsTable::item,
QTableWidget#AssignmentsTable::item, QTableWidget#ParametersTable::item {{
    padding: 1px 6px;
    border-bottom: none;
}}
QTableWidget#AssignmentsTable::item {{
    padding: 3px 4px;
}}
QTableWidget#StatusTable QHeaderView::section,
QTableWidget#ResultsTable QHeaderView::section,
QTableWidget#ParametersTable QHeaderView::section {{
    padding: 3px 6px;
    font-size: 8pt;
}}
QTableWidget#AssignmentsTable QHeaderView::section {{
    padding: 4px 4px;
    font-size: 8pt;
}}

/* Группы ---------------------------------------------------------------- */
QGroupBox {{
    background: #F8FAFD;
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 8px;
    padding: 3px 7px 4px 7px;
    font-size: 8.5pt;
    font-weight: 600;
    color: {TEXT_SECONDARY};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
    color: {TEXT_SECONDARY};
    background: #F8FAFD;
}}

/* Изображения и журнал -------------------------------------------------- */
QLabel#AspectImage {{
    background: #F8FAFD;
    border: 1px solid #E8ECF3;
    border-radius: 8px;
}}
QPlainTextEdit#Log, QTextEdit#log {{
    background: {SURFACE_ALT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px;
    font-family: 'Cascadia Code', 'Consolas', 'Courier New';
    font-size: 8.5pt;
    color: {TEXT_SECONDARY};
    selection-background-color: {ACCENT};
    selection-color: #FFFFFF;
}}
QWidget#PipelineContent {{ background: transparent; }}

/* Прокрутка ------------------------------------------------------------- */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    border-radius: 5px;
    min-height: 36px;
}}
QScrollBar::handle:vertical:hover {{ background: {MUTED}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_STRONG};
    border-radius: 5px;
    min-width: 36px;
}}
QScrollBar::handle:horizontal:hover {{ background: {MUTED}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
"""


def em(k: float = 1.0) -> int:
    """Размер в em относительно шрифта приложения (масштабируется с DPI)."""
    metrics = QFontMetricsF(QApplication.font())
    return max(1, round(metrics.height() * k))


def line_height() -> int:
    """Высота строки текста в пикселях для текущего шрифта."""
    return round(QFontMetricsF(QApplication.font()).height())

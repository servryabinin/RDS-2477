"""Страница «О нас», перенесённая из интерфейса ALPLA."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..assets import load_pixmap
from ..theme import ACCENT, TEXT, TEXT_SECONDARY, em

DESCRIPTION = (
    "CapWatcher — программа технического зрения для контроля качества крышек "
    "на производственной линии.\n\n"
    "Система получает изображения с камер, находит контур крышки, проверяет "
    "дефекты и передаёт итоговый результат на модуль отбраковки."
)

INFO = (
    ("Компания", "ООО Квантрон Групп"),
    ("Технологии", "Python, PySide6, OpenCV"),
    ("ИНН", "6234189553"),
    ("Сайт", "https://kvantron.com/"),
    ("Почта поддержки", "support@kvantron.com"),
)


class AboutPage(QWidget):
    """Карточка с описанием CapWatcher и контактной информацией."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        root = QVBoxLayout(self)
        root.setContentsMargins(em(1.7), em(1.5), em(1.7), em(1.5))

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(em(70))
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(em(2.2), em(2.0), em(2.2), em(2.0))
        card_layout.setSpacing(em(0.9))

        logo_pixmap = load_pixmap("logo.png")
        if not logo_pixmap.isNull():
            logo = QLabel()
            logo.setPixmap(
                logo_pixmap.scaledToWidth(
                    em(18), Qt.TransformationMode.SmoothTransformation
                )
            )
            logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo.setStyleSheet("background:transparent; border:none;")
            card_layout.addWidget(logo)

        brand = QLabel("CapWatcher")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet(
            f"font-size:30px; font-weight:800; color:{ACCENT}; "
            "background:transparent; letter-spacing:0.4px; border:none;"
        )
        card_layout.addWidget(brand)

        description = QLabel(DESCRIPTION)
        description.setWordWrap(True)
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setStyleSheet(
            f"font-size:15px; color:{TEXT_SECONDARY}; background:transparent; border:none;"
        )
        card_layout.addWidget(description)

        info = QWidget()
        info.setStyleSheet("background:transparent; border:none;")
        grid = QGridLayout(info)
        grid.setContentsMargins(0, em(0.5), 0, 0)
        grid.setHorizontalSpacing(em(1.0))
        grid.setVerticalSpacing(em(0.6))
        grid.setColumnStretch(1, 1)
        for row, (name, value) in enumerate(INFO):
            name_label = QLabel(name)
            name_label.setStyleSheet(
                f"font-size:14px; color:{TEXT_SECONDARY}; background:transparent; border:none;"
            )
            value_label = QLabel(value)
            value_label.setWordWrap(True)
            value_label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            value_label.setStyleSheet(
                f"font-size:14px; font-weight:600; color:{TEXT}; "
                "background:transparent; border:none;"
            )
            grid.addWidget(name_label, row, 0, Qt.AlignmentFlag.AlignLeft)
            grid.addWidget(value_label, row, 1, Qt.AlignmentFlag.AlignRight)
        card_layout.addWidget(info)

        centered_card = QHBoxLayout()
        centered_card.addStretch(1)
        centered_card.addWidget(card)
        centered_card.addStretch(1)
        root.addStretch(1)
        root.addLayout(centered_card)
        root.addStretch(1)

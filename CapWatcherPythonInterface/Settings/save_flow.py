"""Переиспользуемые диалоги сохранения настроек."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QMessageBox, QWidget


@dataclass(frozen=True)
class SettingsKind:
    """Тексты диалогов для конкретного типа настроек."""

    title: str
    settings_label: str
    item_label: str
    saved_message: str


RECIPE_SETTINGS_KIND = SettingsKind(
    title="Сохранение рецепта",
    settings_label="Настройки рецепта",
    item_label="рецепта",
    saved_message="Рецепт сохранен!",
)

DETECTOR_SETTINGS_KIND = SettingsKind(
    title="Сохранение настроек детектора",
    settings_label="Настройки детектора",
    item_label="детектора",
    saved_message="Настройки детектора сохранены!",
)

CAMERA_SETTINGS_KIND = SettingsKind(
    title="Сохранение настроек камеры",
    settings_label="Настройки камеры",
    item_label="камеры",
    saved_message="Настройки камеры сохранены!",
)

MODULE_SETTINGS_KIND = SettingsKind(
    title="Сохранение настроек модуля",
    settings_label="Настройки модуля",
    item_label="модуля",
    saved_message="Настройки модуля сохранены!",
)


class SettingsSaveFlow:
    """Единый сценарий сохранения: подтверждение перезаписи и уведомление."""

    def __init__(self, kind: SettingsKind) -> None:
        self.kind = kind

    def confirm_overwrite(
        self,
        parent: QWidget | None,
        camera_label: str,
    ) -> bool:
        """Спрашивает, нужно ли перезаписать настройки с тем же именем."""
        message = (
            f"{self.kind.settings_label} с таким именем для {camera_label} "
            f"уже есть, хотите перезаписать текущие настройки "
            f"{self.kind.item_label}?"
        )
        box = QMessageBox(parent)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(self.kind.title)
        box.setText(message)
        yes_button = box.addButton("Да", QMessageBox.ButtonRole.YesRole)
        no_button = box.addButton("Нет", QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(no_button)
        box.exec()
        return box.clickedButton() is yes_button

    def notify_saved(self, parent: QWidget | None) -> None:
        """Показывает подтверждение успешного сохранения."""
        box = QMessageBox(parent)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(self.kind.title)
        box.setText(self.kind.saved_message)
        box.addButton("ОК", QMessageBox.ButtonRole.AcceptRole)
        box.exec()

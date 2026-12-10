"""Вкладка «Настройки камер и модуля»."""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer, Signal, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QScrollArea,
    QWidget,
)

from Settings import (
    CAMERA_SETTINGS_KIND,
    DEFAULT_CAMERA,
    CAMERA_TYPES,
    CameraSettings,
    CameraSettingsRepository,
    CameraType,
    MODULE_SETTINGS_KIND,
    ModuleSettings,
    ModuleSettingsRepository,
    SettingsSaveFlow,
)
from Communication.Modules import ModuleType, create_module
from Communication.Protocols.protocol_type import ProtocolType

from ..assets import AspectImage, pixmap_from_array
from ..camera_parameters import CameraParameter
from ..image_saving_service import ImageSavingService
from ..theme import ACCENT, em
from ..widgets import (
    SectionPanel,
    PageTopBar,
    WheelSafeComboBox,
    button,
    caption,
    checkbox,
    combo,
    muted,
    restyle,
    spin,
)

logger = logging.getLogger("CapWatcher.Module")
_EMPTY_FRAME_LABEL = "Кадр — | —×— | —"


class SettingsPage(QWidget):
    moduleConnected = Signal(bool)
    moduleTypeChanged = Signal(str)

    def __init__(
        self,
        camera_manager=None,
        parent=None,
        image_saving_service: ImageSavingService | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        self._module_connected = False
        self.last_module_connection_error: str | None = None
        self._restoring_module_selection = False
        self.active_module = None
        self._home = None
        self._visible = False
        self._camera_manager = camera_manager
        self.camera_labels = [camera.label for camera in CAMERA_TYPES]
        self._session = None
        self._session_camera: CameraType | None = None
        self._parameters: list[CameraParameter] = []
        self._building_table = False
        self._suspend_camera = False
        self._suspend_settings = False
        self._preview_on = False
        self.image_saving_service = image_saving_service or ImageSavingService()
        self._image_save_checks: dict[tuple[str, str], object] = {}
        self._image_save_general_checks: dict[str, object] = {}

        self.camera_settings_repo = CameraSettingsRepository()
        self.camera_settings_repo.ensure()
        self._save_flow = SettingsSaveFlow(CAMERA_SETTINGS_KIND)
        self.module_settings_repo = ModuleSettingsRepository()
        self.module_settings_repo.ensure()
        self._module_save_flow = SettingsSaveFlow(MODULE_SETTINGS_KIND)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Слева — настройка параметров, таблица параметров и изображение
        # ------------------------------------------------------------------
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(em(0.45))

        self.camera_settings_panel = self._build_camera_settings_panel()
        left_layout.addWidget(self.camera_settings_panel)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))
        content.addWidget(self._build_parameters_panel(), 3)
        content.addWidget(self._build_preview_panel(), 4)
        left_layout.addLayout(content, 1)

        # ------------------------------------------------------------------
        # Справа — модуль отбраковки и сохранение изображений
        # ------------------------------------------------------------------
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(em(0.45))
        right_layout.addWidget(self._build_module_panel(), 4)
        right_layout.addWidget(self._build_save_panel(), 1)

        root.addWidget(left, 70)
        root.addWidget(right, 30)

        self._refresh_camera_combo()
        self._refresh_settings_combo()

    # ------------------------------------------------------------------
    # Связь с «Главной»
    # ------------------------------------------------------------------
    def set_home(self, home) -> None:
        self._home = home
        if home is not None:
            home.cameraStateChanged.connect(self._on_home_camera_state_changed)
            self.moduleTypeChanged.connect(home.set_module_type)
            selection = home.local_config.active_module_selection
            module_type = selection.get("type", "")
            self._restoring_module_selection = True
            if module_type and self.module_type_combo.findText(module_type) >= 0:
                self.module_type_combo.setCurrentText(module_type)
            profile_name = selection.get("profile", "")
            self._refresh_module_profiles(select_name=profile_name)
            self._apply_module_settings(show_message=False, persist=False)
            self._restoring_module_selection = False
            home.set_module_type(self.module_type_combo.currentText())
        if self._visible:
            self._refresh_camera_combo()
            self._refresh_settings_combo()
            self._activate_selected_camera()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().showEvent(event)
        self._visible = True
        self._refresh_camera_combo()
        self._refresh_settings_combo()
        self._activate_selected_camera()

    def hideEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._visible = False
        self._close_session()
        super().hideEvent(event)

    def _on_home_camera_state_changed(self, camera: CameraType) -> None:
        if not self._visible:
            return
        self._refresh_camera_combo()
        if (
            self._session_camera is not None
            and self._camera_is_busy(self._session_camera)
        ):
            self._close_session()
            self._clear_parameters()
        self._activate_selected_camera()

    def _camera_is_busy(self, camera: CameraType) -> bool:
        return self._home is not None and self._home.is_camera_busy(camera)

    # ------------------------------------------------------------------
    # Блок «Настройка параметров камеры»
    # ------------------------------------------------------------------
    def _build_camera_settings_panel(self) -> PageTopBar:
        panel = PageTopBar("Настройка параметров камеры")
        row = panel.controls
        row.addWidget(QLabel("Камера:"))
        self.camera_combo = WheelSafeComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(10))
        self.camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        row.addWidget(self.camera_combo)

        row.addWidget(QLabel("Настройки:"))
        self.settings_combo = WheelSafeComboBox()
        self.settings_combo.setObjectName("WhiteCombo")
        self.settings_combo.setMinimumWidth(em(13))
        self.settings_combo.currentIndexChanged.connect(
            self._on_settings_selected
        )
        row.addWidget(self.settings_combo)

        row.addWidget(QLabel("Название:"))
        self.name_edit = QLineEdit("Стандартные настройки")
        self.name_edit.setMinimumWidth(em(14))
        self.name_edit.setMaximumWidth(em(30))
        row.addWidget(self.name_edit)

        save_button = button("Сохранить")
        save_button.clicked.connect(self._save_settings)
        row.addWidget(save_button)

        open_button = button("Открыть", "secondary")
        open_button.clicked.connect(self._open_settings)
        row.addWidget(open_button)
        row.addStretch(1)
        return panel

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else DEFAULT_CAMERA

    def _refresh_camera_combo(self) -> None:
        """Обновляет доступность камер: занятые на «Главной» нельзя выбрать."""
        model = self.camera_combo.model()
        current = self._current_camera()
        self._suspend_camera = True
        try:
            for index, camera in enumerate(CAMERA_TYPES):
                busy = self._camera_is_busy(camera)
                item = model.item(index) if hasattr(model, "item") else None
                if item is not None:
                    item.setEnabled(not busy)
                    item.setToolTip(
                        "Камера занята потоком или анализом на «Главной»"
                        if busy
                        else ""
                    )

            def selectable(index: int) -> bool:
                camera = CAMERA_TYPES[index]
                if self._camera_is_busy(camera):
                    return False
                if self._camera_manager is None:
                    return True
                return self._camera_manager.is_connected(camera)

            current_connected = (
                self._camera_manager is None
                or self._camera_manager.is_connected(current)
            )
            has_selectable = any(
                selectable(index) for index in range(len(CAMERA_TYPES))
            )
            if self._camera_is_busy(current) or (
                not current_connected and has_selectable
            ):
                for index in range(len(CAMERA_TYPES)):
                    if selectable(index):
                        self.camera_combo.setCurrentIndex(index)
                        break
        finally:
            self._suspend_camera = False

    def _on_camera_changed(self, _index: int) -> None:
        if self._suspend_camera:
            return
        self._close_session()
        self._refresh_settings_combo()
        if self._visible:
            self._activate_selected_camera()

    def _activate_selected_camera(self) -> None:
        if not self._visible:
            return
        camera = self._current_camera()
        if self._camera_is_busy(camera):
            self._close_session()
            self._clear_parameters()
            QTimer.singleShot(100, self._show_camera_busy_warning)
            return
        if self._session is not None and self._session_camera == camera:
            return
        self._close_session()

        if self._camera_manager is None:
            QMessageBox.warning(self, "Параметры камеры", "Управление камерами недоступно.")
            self._clear_parameters()
            return

        worker = self._camera_manager.open_camera_settings(
            camera, autostart=False
        )
        if worker is None:
            QMessageBox.warning(self, "Параметры камеры", "Камера не подключена.")
            self._clear_parameters()
            return

        self._session = worker
        self._session_camera = camera
        worker.parametersLoaded.connect(self._on_parameters_loaded)
        worker.parametersApplied.connect(self._on_parameters_applied)
        worker.previewChanged.connect(self._on_preview_changed)
        worker.frameReady.connect(self._on_preview_frame)
        worker.failed.connect(self._on_session_failed)
        worker.closed.connect(self._on_session_closed)
        self._clear_parameters()
        self._update_preview_button(False, enabled_button=False)
        self._refresh_settings_combo()
        worker.start()
        logger.info("Открыта сессия настройки камеры %s", camera.label)

    def _show_camera_busy_warning(self) -> None:
        if not self._visible or not self.isVisible():
            return
        QMessageBox.warning(
            self,
            "Параметры камеры",
            "Камера занята на «Главной» странице: выключите поток или анализ.",
        )

    def _close_session(self) -> None:
        camera = self._session_camera
        self._session = None
        self._session_camera = None
        self._preview_on = False
        self._update_preview_button(False, enabled_button=False)
        if camera is not None and self._camera_manager is not None:
            self._camera_manager.close_camera_settings(camera)

    def _on_session_closed(self, camera: CameraType) -> None:
        if camera != self._session_camera:
            return
        self._session = None
        self._session_camera = None
        self._preview_on = False
        self._update_preview_button(False, enabled_button=False)

    def _on_session_failed(self, camera: CameraType, message: str) -> None:
        if camera != self._session_camera:
            return
        self._preview_on = False
        self._update_preview_button(False, enabled_button=False)
        self._clear_parameters()
        QMessageBox.warning(self, "Параметры камеры", message)

    # ------------------------------------------------------------------
    # Сохранённые настройки камеры
    # ------------------------------------------------------------------
    def _refresh_settings_combo(self, select_name: str | None = None) -> None:
        previous = (
            select_name
            or (self._home.local_config.selection_for(self._current_camera(), "camera") if self._home is not None and self._home.local_config is not None else None)
            or self.name_edit.text().strip()
            or self.settings_combo.currentText().strip()
        )
        settings_list = self.camera_settings_repo.list_for_camera(
            self._current_camera()
        )
        self._suspend_settings = True
        try:
            self.settings_combo.clear()
            selected = -1
            for index, settings in enumerate(settings_list):
                self.settings_combo.addItem(settings.name, settings)
                if settings.name == previous:
                    selected = index
            if selected < 0 and settings_list:
                selected = 0
            if selected >= 0:
                self.settings_combo.setCurrentIndex(selected)
        finally:
            self._suspend_settings = False

    def _on_settings_selected(self, _index: int) -> None:
        if self._suspend_settings:
            return
        settings = self.settings_combo.currentData()
        if isinstance(settings, CameraSettings):
            self.name_edit.setText(settings.name)
            self._apply_settings(settings)

    def _open_settings(self) -> None:
        self.camera_settings_repo.ensure()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.camera_settings_repo.folder)))

    def _apply_settings(self, settings: CameraSettings) -> None:
        if self._session is None:
            QMessageBox.warning(
                self,
                self._save_flow.kind.title,
                "Камера недоступна для применения настроек.",
            )
            return
        logger.info(
            "Применяются настройки камеры %s: %s",
            settings.camera_type.label,
            settings.name,
        )
        self._session.request_apply(settings.parameters)

    def _save_settings(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(
                self,
                self._save_flow.kind.title,
                "Введите название настроек камеры.",
            )
            return
        if not self._parameters:
            QMessageBox.warning(
                self,
                self._save_flow.kind.title,
                "Параметры камеры ещё не загружены.",
            )
            return
        camera = self._current_camera()
        parameters = {
            parameter.node_id: parameter.value
            for parameter in self._parameters
            if parameter.value is not None
            and parameter.node_type not in ("Category", "Command")
        }
        settings = CameraSettings(
            name=name,
            camera_type=camera,
            parameters=parameters,
        )
        if self.camera_settings_repo.exists(camera, name):
            if not self._save_flow.confirm_overwrite(self, camera.label):
                return
        try:
            self.camera_settings_repo.save(settings)
        except OSError as exc:
            logger.exception(
                "Не удалось сохранить настройки камеры %s (%s)",
                camera.label,
                name,
            )
            QMessageBox.critical(
                self,
                self._save_flow.kind.title,
                f"Не удалось сохранить настройки камеры:\n{exc}",
            )
            return
        self._save_flow.notify_saved(self)
        self._refresh_settings_combo(select_name=name)
        logger.info("Сохранены настройки камеры %s: %s", camera.label, name)
        if self._home is not None:
            self._home.refresh_assignments()

    # ------------------------------------------------------------------
    # Блок «Параметры камеры»
    # ------------------------------------------------------------------
    def _build_parameters_panel(self) -> SectionPanel:
        panel = SectionPanel("Параметры камеры")
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

        self.parameters_table = QTableWidget(0, 3)
        self.parameters_table.setHorizontalHeaderLabels(
            ["Параметр", "Значение", "Тип"]
        )
        self.parameters_table.setObjectName("ParametersTable")
        self.parameters_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        self.parameters_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectItems
        )
        self.parameters_table.setAlternatingRowColors(True)
        self.parameters_table.setShowGrid(True)
        self.parameters_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.parameters_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.parameters_table.setMinimumHeight(0)

        header = self.parameters_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setHighlightSections(False)

        vertical = self.parameters_table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vertical.setMinimumSectionSize(em(1.2))
        vertical.setDefaultSectionSize(em(1.8))

        self.parameters_table.itemChanged.connect(self._on_parameter_changed)
        panel.body.addWidget(self.parameters_table, 1)
        return panel

    def _fill_parameters_table(
        self, rows: list[CameraParameter], keep_scroll: bool = True
    ) -> None:
        scroll_value = (
            self.parameters_table.verticalScrollBar().value()
            if keep_scroll
            else 0
        )
        self._building_table = True
        self.parameters_table.setUpdatesEnabled(False)
        try:
            self.parameters_table.setRowCount(0)
            self.parameters_table.setRowCount(len(rows))
            for row, parameter in enumerate(rows):
                indent = "    " * parameter.depth
                name_item = QTableWidgetItem(f"{indent}{parameter.name}")
                name_item.setFlags(
                    Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
                )
                if parameter.node_type == "Category":
                    font = name_item.font()
                    font.setBold(True)
                    name_item.setFont(font)
                    name_item.setForeground(QColor(ACCENT))
                name_item.setToolTip(parameter.node_id)
                self.parameters_table.setItem(row, 0, name_item)

                value_item = QTableWidgetItem(parameter.value_text)
                flags = (
                    Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
                )
                if parameter.editable:
                    flags |= Qt.ItemFlag.ItemIsEditable
                value_item.setFlags(flags)
                value_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                hint = f"Доступ: {parameter.access_mode}"
                if parameter.enum_values:
                    hint += "\n" + ", ".join(parameter.enum_values)
                value_item.setToolTip(hint)
                self.parameters_table.setItem(row, 1, value_item)

                type_item = QTableWidgetItem(parameter.node_type)
                type_item.setFlags(
                    Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
                )
                type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.parameters_table.setItem(row, 2, type_item)
        finally:
            self.parameters_table.setUpdatesEnabled(True)
            self._building_table = False
            bar = self.parameters_table.verticalScrollBar()
            bar.setValue(min(scroll_value, bar.maximum()))

    def _on_parameter_changed(self, item: QTableWidgetItem) -> None:
        if self._building_table or item.column() != 1:
            return
        row = item.row()
        if row < 0 or row >= len(self._parameters):
            return
        parameter = self._parameters[row]
        if not parameter.editable:
            return
        try:
            value = self._parse_parameter_value(parameter, item.text())
        except ValueError as exc:
            QMessageBox.warning(
                self,
                "Параметры камеры",
                str(exc) or "Некорректное значение параметра.",
            )
            self._restore_parameter_value(item, parameter)
            return
        parameter.value = value
        if self._session is None:
            QMessageBox.warning(self, "Параметры камеры", "Камера недоступна для изменения параметра.")
            self._restore_parameter_value(item, parameter)
            return
        self._session.request_apply({parameter.node_id: value})

    @staticmethod
    def _parse_parameter_value(
        parameter: CameraParameter, text: str
    ) -> object:
        text = text.strip()
        if parameter.node_type == "Integer":
            try:
                return int(text)
            except ValueError as exc:
                raise ValueError(
                    f"Для параметра «{parameter.name}» нужно целое число."
                ) from exc
        if parameter.node_type == "Float":
            try:
                return float(text.replace(",", "."))
            except ValueError as exc:
                raise ValueError(
                    f"Для параметра «{parameter.name}» нужно число."
                ) from exc
        if parameter.node_type == "Boolean":
            lowered = text.casefold()
            if lowered in ("1", "true", "yes", "on", "да", "вкл"):
                return True
            if lowered in ("0", "false", "no", "off", "нет", "выкл"):
                return False
            raise ValueError(
                f"Для параметра «{parameter.name}» укажите True или False."
            )
        if (
            parameter.node_type == "Enumeration"
            and parameter.enum_values
            and text not in parameter.enum_values
        ):
            raise ValueError(
                f"Недопустимое значение «{text}». Допустимые: "
                + ", ".join(parameter.enum_values)
            )
        return text

    def _restore_parameter_value(
        self, item: QTableWidgetItem, parameter: CameraParameter
    ) -> None:
        self._building_table = True
        try:
            item.setText(parameter.value_text)
        finally:
            self._building_table = False

    def _clear_parameters(self) -> None:
        self._parameters = []
        self._fill_parameters_table([], keep_scroll=False)
        self.preview_image.clear_image()
        self.frame_caption.setText(_EMPTY_FRAME_LABEL)

    def _on_parameters_loaded(self, camera: CameraType, rows) -> None:
        if camera != self._session_camera:
            return
        self._parameters = list(rows)
        self._fill_parameters_table(self._parameters, keep_scroll=False)
        logger.info("Загружено параметров камеры %s: %d", camera.label, len(rows))
        selected = self.settings_combo.currentData()
        if isinstance(selected, CameraSettings) and selected.parameters:
            self._apply_settings(selected)
        self._update_preview_button(self._preview_on, enabled_button=True)

    def _on_parameters_applied(
        self, camera: CameraType, rows, message: str
    ) -> None:
        if camera != self._session_camera:
            return
        self._parameters = list(rows)
        self._fill_parameters_table(self._parameters)
        if message:
            logger.error("Ошибка применения параметров камеры %s: %s", camera.label, message)
            QMessageBox.warning(self, "Параметры камеры", message)
        else:
            logger.info("Параметры камеры %s применены", camera.label)

    # ------------------------------------------------------------------
    # Блок «Изображение для настройки»
    # ------------------------------------------------------------------
    def _build_preview_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

        self.preview_image = AspectImage()
        panel.body.addWidget(self.preview_image, 1)

        self.frame_caption = caption(_EMPTY_FRAME_LABEL)
        panel.body.addWidget(self.frame_caption)

        self.preview_button = button("Поток: выкл", "muted")
        self.preview_button.setMinimumHeight(em(1.9))
        self.preview_button.setEnabled(False)
        self.preview_button.clicked.connect(self._toggle_preview)
        panel.body.addWidget(self.preview_button)
        return panel

    def _toggle_preview(self) -> None:
        if self._session is None:
            return
        if self._preview_on:
            self.preview_button.setEnabled(False)
            self._session.request_preview(False)
        else:
            self.preview_button.setEnabled(False)
            self._session.request_preview(True)

    def _on_preview_changed(self, camera: CameraType, enabled: bool) -> None:
        if camera != self._session_camera:
            return
        self._preview_on = enabled
        self._update_preview_button(enabled, enabled_button=True)

    def _update_preview_button(self, enabled: bool, *, enabled_button: bool) -> None:
        self.preview_button.setText("Поток: вкл" if enabled else "Поток: выкл")
        self.preview_button.setObjectName("DarkButton" if enabled else "MutedButton")
        self.preview_button.setEnabled(enabled_button)
        restyle(self.preview_button)

    def _on_preview_frame(self, camera: CameraType, image, meta) -> None:
        if camera != self._session_camera:
            return
        self.preview_image.setSourcePixmap(pixmap_from_array(image))
        self.frame_caption.setText(meta.label())

    # ------------------------------------------------------------------
    # Модуль отбраковки
    # ------------------------------------------------------------------
    def _build_module_panel(self) -> SectionPanel:
        panel = SectionPanel("Настройка параметров модуля")

        profile_panel = SectionPanel("Профиль модуля")
        profile_host = QFrame()
        profile_host.setObjectName("TopBar")
        profile_content = QVBoxLayout(profile_host)
        profile_content.setContentsMargins(em(0.6), em(0.4), em(0.6), em(0.4))
        profile_content.setSpacing(em(0.4))
        profile_row = QHBoxLayout()
        profile_row.setSpacing(em(0.4))
        profile_row.addWidget(QLabel("Тип модуля:"))
        self.module_type_combo = combo([item.value for item in ModuleType])
        self.module_type_combo.setObjectName("WhiteCombo")
        self.module_type_combo.currentTextChanged.connect(self._on_module_type_changed)
        profile_row.addWidget(self.module_type_combo, 1)
        profile_row.addWidget(QLabel("Настройки:"))
        self.module_profile_combo = WheelSafeComboBox()
        self.module_profile_combo.setObjectName("WhiteCombo")
        self.module_profile_combo.currentIndexChanged.connect(
            self._on_module_profile_selected
        )
        profile_row.addWidget(self.module_profile_combo, 1)
        profile_content.addLayout(profile_row)

        name_row = QHBoxLayout()
        name_row.setSpacing(em(0.4))
        name_row.addWidget(QLabel("Название:"))
        self.module_name_edit = QLineEdit("Профиль 1")
        name_row.addWidget(self.module_name_edit, 1)
        save_button = button("Сохранить")
        save_button.clicked.connect(self._save_module_settings)
        name_row.addWidget(save_button)
        open_button = button("Открыть", "secondary")
        open_button.clicked.connect(self._open_module_settings_folder)
        name_row.addWidget(open_button)
        profile_content.addLayout(name_row)
        profile_panel.body.addWidget(profile_host)
        panel.body.addWidget(profile_panel)

        connection_panel = SectionPanel("Подключение")
        connection_host = QFrame()
        connection_host.setObjectName("TopBar")
        connection_content = QVBoxLayout(connection_host)
        connection_content.setContentsMargins(em(0.6), em(0.4), em(0.6), em(0.4))
        connection_content.setSpacing(em(0.3))
        connection_row = QHBoxLayout()
        connection_row.setSpacing(em(0.4))
        connection_row.addWidget(QLabel("Тип соединения:"))
        self.module_connection_combo = combo([item.value for item in ProtocolType])
        self.module_connection_combo.setObjectName("WhiteCombo")
        self.module_connection_combo.currentTextChanged.connect(
            self._update_module_connection_fields
        )
        connection_row.addWidget(self.module_connection_combo, 1)
        connection_content.addLayout(connection_row)

        ip_row = QHBoxLayout()
        ip_row.setSpacing(em(0.4))
        self.module_ip_label = QLabel("IP-адрес:")
        ip_row.addWidget(self.module_ip_label)
        self.module_ip_edit = QLineEdit("192.168.1.10")
        ip_row.addWidget(self.module_ip_edit, 1)
        connection_content.addLayout(ip_row)

        port_row = QHBoxLayout()
        port_row.setSpacing(em(0.4))
        self.module_port_label = QLabel("Порт:")
        port_row.addWidget(self.module_port_label)
        self.module_port_spin = spin(502, 1, 65535)
        port_row.addWidget(self.module_port_spin, 1)
        connection_content.addLayout(port_row)

        serial_row = QHBoxLayout()
        serial_row.setSpacing(em(0.4))
        self.module_serial_label = QLabel("COM-порт:")
        serial_row.addWidget(self.module_serial_label)
        self.module_serial_edit = QLineEdit("COM1")
        serial_row.addWidget(self.module_serial_edit, 1)
        connection_content.addLayout(serial_row)

        modbus_row = QHBoxLayout()
        modbus_row.setSpacing(em(0.4))
        self.module_modbus_address_label = QLabel("Адрес устройства Modbus:")
        self.module_modbus_address_label.setToolTip(
            "Для Modbus RTU это адрес ведомого устройства. Для Modbus TCP — Unit ID, "
            "который обычно нужен при подключении через шлюз; прямые TCP-устройства "
            "часто его игнорируют. Значение должно совпадать с настройкой оборудования."
        )
        modbus_row.addWidget(self.module_modbus_address_label)
        self.module_modbus_address_spin = spin(1, 1, 247)
        modbus_row.addWidget(self.module_modbus_address_spin, 1)
        connection_content.addLayout(modbus_row)

        serial_settings_row = QHBoxLayout()
        serial_settings_row.setSpacing(em(0.4))
        self.module_serial_settings_label = QLabel("Скорость / чётность:")
        serial_settings_row.addWidget(self.module_serial_settings_label)
        self.module_serial_baudrate_spin = spin(9600, 300, 921600)
        serial_settings_row.addWidget(self.module_serial_baudrate_spin, 1)
        self.module_serial_parity_combo = combo(["N", "E", "O"])
        self.module_serial_parity_combo.setObjectName("WhiteCombo")
        serial_settings_row.addWidget(self.module_serial_parity_combo)
        connection_content.addLayout(serial_settings_row)

        self.connect_button = button("Подключиться")
        self.connect_button.clicked.connect(self._toggle_module)
        self.module_state = muted("Не подключён")
        connection_header = connection_panel.layout().itemAt(0).widget()
        connection_header.layout().addWidget(self.connect_button)
        connection_header.layout().addWidget(self.module_state)

        connection_panel.body.addWidget(connection_host)
        panel.body.addWidget(connection_panel)

        self.module_table = QTableWidget(len(self.camera_labels) + 4, 3)
        self.module_table.setObjectName("ParametersTable")
        self.module_table.setHorizontalHeaderLabels(
            ["Камера / параметр", "Расстояние от датчика, тики", "Регистр"]
        )
        self.module_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.module_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.module_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.module_table.setAlternatingRowColors(True)
        self.module_table.setShowGrid(False)
        self.module_table.setMinimumHeight(em(20))
        self.module_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        header = self.module_table.horizontalHeader()
        for column in range(3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        header.setHighlightSections(False)
        vertical = self.module_table.verticalHeader()
        vertical.setVisible(False)
        vertical.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        vertical.setMinimumSectionSize(em(1.5))
        vertical.setDefaultSectionSize(em(2))

        self.module_camera_values: dict[str, tuple[object, object]] = {}
        self.module_boolean_registers: dict[str, object] = {}
        table_rows = self.camera_labels + [
            "Отбраковщик",
            "Отбраковщик вкл/выкл",
            "Звуковой сигнал вкл/выкл",
            "Качество",
        ]
        for row, title in enumerate(table_rows):
            item = QTableWidgetItem(title)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.module_table.setItem(row, 0, item)
            if row <= len(self.camera_labels):
                distance = spin(0, 0, 2_147_483_647)
                register = spin(0, 0, 65_535)
                self.module_table.setCellWidget(row, 1, distance)
                self.module_table.setCellWidget(row, 2, register)
                key = "Отбраковщик" if row == len(self.camera_labels) else title
                self.module_camera_values[key] = (distance, register)
            elif title == "Качество":
                self.module_quality_register = spin(0, 0, 65_535)
                self.module_quality_register.setToolTip(
                    "Holding-регистр для значения 1 = OK, 2 = NG"
                )
                self.module_table.setCellWidget(
                    row, 2, self.module_quality_register
                )
            else:
                state = checkbox("", row == len(self.camera_labels) + 1)
                self.module_table.setCellWidget(row, 1, state)
                register = spin(0, 0, 65_535)
                self.module_table.setCellWidget(row, 2, register)
                if row == len(self.camera_labels) + 1:
                    self.module_rejector_enabled = state
                    self.module_boolean_registers["Отбраковщик вкл/выкл"] = register
                else:
                    self.module_sound_enabled = state
                    self.module_boolean_registers["Звуковой сигнал вкл/выкл"] = register

        table_scroll = QScrollArea()
        table_scroll.setWidgetResizable(True)
        table_scroll.setFrameShape(QFrame.Shape.NoFrame)
        table_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        table_scroll.setMinimumHeight(0)
        table_scroll.setWidget(self.module_table)
        panel.body.addWidget(table_scroll, 1)
        self.apply_module_button = button("Применить", "dark")
        self.apply_module_button.setMinimumHeight(em(1.9))
        self.apply_module_button.clicked.connect(self._apply_module_settings)
        apply_row = QHBoxLayout()
        apply_row.addWidget(self.apply_module_button, 1)
        panel.body.addLayout(apply_row)
        self._refresh_module_profiles()
        self._update_module_connection_fields()
        return panel

    def _update_module_connection_fields(self, *_args) -> None:
        show_network = self.module_connection_combo.currentText() in {
            "TCP",
            "UDP",
        }
        show_serial = self.module_connection_combo.currentText() in {
            "USB",
            "RS-232",
            "RS-485",
        }
        for widget in (
            self.module_ip_label,
            self.module_ip_edit,
            self.module_port_label,
            self.module_port_spin,
        ):
            widget.setEnabled(show_network)
        self.module_serial_label.setEnabled(show_serial)
        self.module_serial_edit.setEnabled(show_serial)
        self.module_serial_settings_label.setEnabled(show_serial)
        self.module_serial_baudrate_spin.setEnabled(show_serial)
        self.module_serial_parity_combo.setEnabled(show_serial)
        if self.module_connection_combo.currentText() in {"TCP", "UDP"}:
            self.module_modbus_address_label.setText("Unit ID:")
        else:
            self.module_modbus_address_label.setText("Адрес устройства (Slave ID):")

    def _on_module_type_changed(self, *_args) -> None:
        self._refresh_module_profiles()
        self._persist_module_selection()

    def _refresh_module_profiles(self, *_args, select_name: str | None = None) -> None:
        module_type = self.module_type_combo.currentText()
        current_name = select_name or self.module_profile_combo.currentText()
        profiles = self.module_settings_repo.list_for_module(module_type)
        self.module_profile_combo.blockSignals(True)
        self.module_profile_combo.clear()
        self.module_profile_combo.addItems([profile.name for profile in profiles])
        index = self.module_profile_combo.findText(current_name)
        if index < 0 and profiles:
            index = 0
        if index >= 0:
            self.module_profile_combo.setCurrentIndex(index)
        self.module_profile_combo.blockSignals(False)
        if profiles and index >= 0:
            self._load_module_settings(profiles[index])
        else:
            self._load_module_settings(
                ModuleSettings(
                    name=current_name or "Профиль 1",
                    module_type=module_type,
                    serial_baudrate=(
                        19200 if "PROMPOWER" in module_type.upper() else 9600
                    ),
                    serial_parity=(
                        "E" if "PROMPOWER" in module_type.upper() else "N"
                    ),
                )
            )

    def _on_module_profile_selected(self, index: int) -> None:
        if index < 0:
            return
        name = self.module_profile_combo.itemText(index)
        try:
            settings = self.module_settings_repo.load(
                self.module_type_combo.currentText(), name
            )
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(
                self, "Настройки модуля", f"Не удалось загрузить профиль:\n{exc}"
            )
            return
        self._load_module_settings(settings)
        self._persist_module_selection()

    def _persist_module_selection(self) -> None:
        if self._restoring_module_selection or self._home is None:
            return
        self._home.local_config.set_active_module(
            self.module_type_combo.currentText(),
            self.module_profile_combo.currentText() or self.module_name_edit.text(),
        )

    def _load_module_settings(self, settings: ModuleSettings) -> None:
        self.module_name_edit.setText(settings.name)
        connection_index = self.module_connection_combo.findText(
            settings.connection_type
        )
        self.module_connection_combo.setCurrentIndex(
            connection_index if connection_index >= 0 else 0
        )
        self.module_ip_edit.setText(settings.ip_address)
        self.module_port_spin.setValue(settings.port)
        self.module_serial_edit.setText(settings.serial_port)
        self.module_modbus_address_spin.setValue(settings.modbus_address)
        self.module_serial_baudrate_spin.setValue(settings.serial_baudrate)
        self.module_serial_parity_combo.setCurrentText(settings.serial_parity)
        self.module_quality_register.setValue(settings.quality_register)
        for key, widgets in self.module_camera_values.items():
            values = settings.camera_mappings.get(key, {})
            default_distance = (
                settings.rejector_distance_ticks if key == "Отбраковщик" else 0
            )
            default_register = (
                settings.rejector_register if key == "Отбраковщик" else 0
            )
            widgets[0].setValue(values.get("DistanceTicks", default_distance))
            widgets[1].setValue(values.get("Register", default_register))
        self.module_rejector_enabled.setChecked(settings.rejector_enabled)
        self.module_sound_enabled.setChecked(settings.sound_enabled)
        self.module_boolean_registers["Отбраковщик вкл/выкл"].setValue(
            settings.rejector_enabled_register
        )
        self.module_boolean_registers["Звуковой сигнал вкл/выкл"].setValue(
            settings.sound_enabled_register
        )

    def _current_module_settings(self) -> ModuleSettings:
        camera_mappings = {
            key: {
                "DistanceTicks": distance.value(),
                "Register": register.value(),
            }
            for key, (distance, register) in self.module_camera_values.items()
            if key != "Отбраковщик"
        }
        rejector_distance, rejector_register = self.module_camera_values[
            "Отбраковщик"
        ]
        return ModuleSettings(
            name=self.module_name_edit.text().strip(),
            module_type=self.module_type_combo.currentText(),
            connection_type=self.module_connection_combo.currentText(),
            ip_address=self.module_ip_edit.text().strip(),
            port=self.module_port_spin.value(),
            serial_port=self.module_serial_edit.text().strip(),
            modbus_address=self.module_modbus_address_spin.value(),
            serial_baudrate=self.module_serial_baudrate_spin.value(),
            serial_parity=self.module_serial_parity_combo.currentText(),
            camera_mappings=camera_mappings,
            rejector_enabled=self.module_rejector_enabled.isChecked(),
            sound_enabled=self.module_sound_enabled.isChecked(),
            rejector_enabled_register=self.module_boolean_registers[
                "Отбраковщик вкл/выкл"
            ].value(),
            sound_enabled_register=self.module_boolean_registers[
                "Звуковой сигнал вкл/выкл"
            ].value(),
            rejector_distance_ticks=rejector_distance.value(),
            rejector_register=rejector_register.value(),
            quality_register=self.module_quality_register.value(),
        )

    def _apply_module_settings(
        self, *, show_message: bool = True, persist: bool = True
    ) -> None:
        self.last_module_connection_error = None
        settings = self._current_module_settings()
        previous_module = self.active_module
        if previous_module is not None:
            try:
                previous_module.disconnect()
            except OSError:
                logger.exception("Ошибка отключения предыдущего модуля")
        try:
            module = create_module(
                ModuleType.from_value(settings.module_type),
                ProtocolType.from_value(settings.connection_type),
            )
            module.apply_settings(settings)
        except (ValueError, TypeError) as exc:
            logger.exception("Не удалось создать или настроить модуль")
            QMessageBox.warning(
                self, "Настройки модуля", f"Не удалось применить настройки:\n{exc}"
            )
            return
        self.active_module = module
        connection_error = None
        try:
            module.connect(settings)
        except (OSError, ConnectionError, RuntimeError, ValueError) as exc:
            connection_error = str(exc)
            self.last_module_connection_error = connection_error
            logger.exception(
                "Не удалось подключить модуль %s, профиль %s",
                settings.module_type,
                settings.name,
            )
        else:
            logger.info(
                "Для работы выбран модуль %s, профиль %s; подключение %s",
                settings.module_type,
                settings.name,
                "установлено" if module.connected else "не установлено",
            )
        self.moduleTypeChanged.emit(settings.module_type)
        if self._home is not None:
            self._home.set_active_module(module)
            if persist:
                self._persist_module_selection()
        self._set_module_connection_state(module.connected)
        if show_message:
            if connection_error:
                QMessageBox.warning(
                    self,
                    "Настройки модуля",
                    "Настройки применены, но соединение не установлено:\n"
                    f"{connection_error}",
                )
            else:
                QMessageBox.information(
                    self,
                    "Настройки модуля",
                    "Настройки применены. Выбранный модуль подключён.",
                )

    def _save_module_settings(self) -> None:
        settings = self._current_module_settings()
        if not settings.name:
            QMessageBox.warning(self, "Настройки модуля", "Введите название профиля.")
            return
        if self.module_settings_repo.exists(settings.module_type, settings.name):
            if not self._module_save_flow.confirm_overwrite(
                self, settings.module_type
            ):
                return
        try:
            self.module_settings_repo.save(settings)
        except OSError as exc:
            logger.exception("Не удалось сохранить профиль модуля %s", settings.name)
            QMessageBox.critical(
                self, "Настройки модуля", f"Не удалось сохранить профиль:\n{exc}"
            )
            return
        self._module_save_flow.notify_saved(self)
        self._refresh_module_profiles(select_name=settings.name)
        self._persist_module_selection()
        logger.info(
            "Сохранён профиль модуля %s (%s)", settings.name, settings.module_type
        )

    def _open_module_settings_folder(self) -> None:
        self.module_settings_repo.ensure()
        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.module_settings_repo.folder))
        )

    def _toggle_module(self) -> None:
        module = self.active_module
        if module is not None and module.connected:
            try:
                module.disconnect()
            except OSError as exc:
                logger.exception("Ошибка отключения модуля")
                QMessageBox.warning(
                    self,
                    "Отключение модуля",
                    f"Не удалось корректно закрыть соединение:\n{exc}",
                )
            self._set_module_connection_state(False)
            logger.info("Модуль отключён пользователем")
            return

        settings = self._current_module_settings()
        try:
            module = create_module(
                ModuleType.from_value(settings.module_type),
                ProtocolType.from_value(settings.connection_type),
            )
            module.apply_settings(settings)
            self.active_module = module
            module.connect(module.settings)
        except (OSError, ConnectionError, RuntimeError, ValueError) as exc:
            logger.exception(
                "Не удалось подключить модуль %s, профиль %s",
                settings.module_type,
                settings.name,
            )
            self._set_module_connection_state(False)
            if self._home is not None and module is not None:
                self._home.set_active_module(module)
            QMessageBox.warning(
                self,
                "Подключение модуля",
                f"Не удалось подключиться к модулю:\n{exc}",
            )
            return
        self.moduleTypeChanged.emit(settings.module_type)
        if self._home is not None:
            self._home.set_active_module(module)
            self._persist_module_selection()
        self._set_module_connection_state(True)
        logger.info(
            "Модуль подключён: %s, профиль %s, протокол %s",
            settings.module_type,
            settings.name,
            settings.connection_type,
        )

    def disconnect_active_module(self) -> None:
        if self.active_module is not None:
            try:
                self.active_module.disconnect()
            except OSError:
                logger.exception("Ошибка отключения модуля при закрытии приложения")
            finally:
                self._set_module_connection_state(False)

    def _set_module_connection_state(self, connected: bool) -> None:
        self._module_connected = connected
        self.connect_button.setText(
            "Отключиться" if connected else "Подключиться"
        )
        self.module_state.setText("Подключён" if connected else "Не подключён")
        self.module_state.setObjectName("OkText" if connected else "Muted")
        restyle(self.module_state)
        self.moduleConnected.emit(connected)

    # ------------------------------------------------------------------
    # Сохранение изображений
    # ------------------------------------------------------------------
    def _build_save_panel(self) -> SectionPanel:
        panel = SectionPanel("Сохранение изображений")
        self.image_save_table = QTableWidget(2, len(CAMERA_TYPES) + 2)
        self.image_save_table.setObjectName("ParametersTable")
        self.image_save_table.setHorizontalHeaderLabels(
            ["Результат", "Общие", *(camera.label for camera in CAMERA_TYPES)]
        )
        self.image_save_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.image_save_table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )
        self.image_save_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.image_save_table.setShowGrid(False)
        self.image_save_table.setAlternatingRowColors(True)
        self.image_save_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.image_save_table.verticalHeader().setVisible(False)
        header = self.image_save_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        header.setHighlightSections(False)
        self.image_save_table.setColumnWidth(0, em(5.5))
        self.image_save_table.setColumnWidth(1, em(7))
        for column in range(2, len(CAMERA_TYPES) + 2):
            self.image_save_table.setColumnWidth(column, em(9.5))
        self.image_save_table.setMinimumWidth(
            em(5.5) + em(7) + len(CAMERA_TYPES) * em(9.5)
        )
        self.image_save_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.image_save_table.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        for row in range(2):
            self.image_save_table.setRowHeight(row, em(1.7))

        for row, category in enumerate(("OK", "NG")):
            self.image_save_table.setItem(row, 0, QTableWidgetItem(category))
            general_check = checkbox(
                "", self.image_saving_service.general_rules[category]
            )
            self._image_save_general_checks[category] = general_check
            self.image_save_table.setCellWidget(row, 1, general_check)
            general_check.toggled.connect(self._save_image_saving_settings)
            for column, camera in enumerate(CAMERA_TYPES, start=2):
                check = checkbox(
                    "", self.image_saving_service.camera_rules[camera.code][category]
                )
                self._image_save_checks[(camera.code, category)] = check
                self.image_save_table.setCellWidget(row, column, check)
                check.toggled.connect(self._save_image_saving_settings)

        table_scroll = QScrollArea()
        table_scroll.setWidgetResizable(True)
        table_scroll.setFrameShape(QFrame.Shape.NoFrame)
        table_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        table_scroll.setWidget(self.image_save_table)
        table_scroll.setMinimumHeight(em(5.3))
        table_scroll.setMaximumHeight(em(6.5))
        panel.body.addWidget(table_scroll)

        cycle_row = QHBoxLayout()
        cycle_row.addWidget(QLabel("Цикл сохранения кадров, часы:"))
        self.image_save_cycle_spin = spin(
            self.image_saving_service.rotation_hours, 1, 720
        )
        cycle_row.addWidget(self.image_save_cycle_spin, 1)
        panel.body.addLayout(cycle_row)
        self.image_save_cycle_spin.valueChanged.connect(
            self._save_image_saving_settings
        )

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Базовая папка сохранения:"))
        self.image_save_path_edit = QLineEdit(
            str(self.image_saving_service.current_directory)
        )
        self.image_save_path_edit.setReadOnly(True)
        folder_row.addWidget(self.image_save_path_edit, 1)
        open_folder_button = button("Открыть", "secondary")
        open_folder_button.clicked.connect(self._open_saved_images_folder)
        folder_row.addWidget(open_folder_button)
        panel.body.addLayout(folder_row)
        return panel

    def _save_image_saving_settings(self, *_args) -> None:
        try:
            self.image_saving_service.configure(
                base_directory=self.image_saving_service.current_directory,
                rotation_hours=self.image_save_cycle_spin.value(),
                camera_rules={
                    camera.code: {
                        category: self._image_save_checks[
                            (camera.code, category)
                        ].isChecked()
                        for category in ("OK", "NG")
                    }
                    for camera in CAMERA_TYPES
                },
                general_rules={
                    category: self._image_save_general_checks[
                        category
                    ].isChecked()
                    for category in ("OK", "NG")
                },
            )
        except (OSError, ValueError) as exc:
            logger.exception("Не удалось сохранить параметры хранения изображений")
            QMessageBox.warning(
                self,
                "Сохранение изображений",
                f"Не удалось сохранить параметры:\n{exc}",
            )
        else:
            logger.info(
                "Сохранены параметры записи кадров: %s",
                self.image_saving_service.to_dict(),
            )

    def _open_saved_images_folder(self) -> None:
        try:
            directory = self.image_saving_service.ensure_base_directory()
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Сохранение изображений",
                f"Не удалось открыть папку:\n{exc}",
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

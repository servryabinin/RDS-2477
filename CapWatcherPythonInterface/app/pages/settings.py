"""Вкладка «Настройки камер и модуля»."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Settings import (
    CAMERA_SETTINGS_KIND,
    CAMERA_TYPES,
    CameraSettings,
    CameraSettingsRepository,
    CameraType,
    SettingsSaveFlow,
)

from ..assets import AspectImage, pixmap_from_array
from ..camera_parameters import CameraParameter
from ..theme import ACCENT, em
from ..widgets import (
    SectionPanel,
    button,
    caption,
    checkbox,
    combo,
    form_grid,
    muted,
    restyle,
    separator,
    spin,
)

CAMERAS = [camera.label for camera in CAMERA_TYPES]
_EMPTY_FRAME_LABEL = "Кадр — | —×— | —"


class SettingsPage(QWidget):
    moduleConnected = Signal(bool)

    def __init__(self, camera_manager=None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        self._module_connected = False
        self._home = None
        self._visible = False
        self._camera_manager = camera_manager
        self._session = None
        self._session_camera: CameraType | None = None
        self._parameters: list[CameraParameter] = []
        self._building_table = False
        self._suspend_camera = False
        self._suspend_settings = False
        self._preview_on = False

        self.camera_settings_repo = CameraSettingsRepository()
        self.camera_settings_repo.ensure()
        self._save_flow = SettingsSaveFlow(CAMERA_SETTINGS_KIND)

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
        right_layout.addWidget(self._build_module_panel(), 3)
        right_layout.addWidget(self._build_save_panel(), 2)

        root.addWidget(left, 62)
        root.addWidget(right, 38)

        self._refresh_camera_combo()
        self._refresh_settings_combo()

    # ------------------------------------------------------------------
    # Связь с «Главной»
    # ------------------------------------------------------------------
    def set_home(self, home) -> None:
        self._home = home
        if home is not None:
            home.cameraStateChanged.connect(self._on_home_camera_state_changed)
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
    def _build_camera_settings_panel(self) -> SectionPanel:
        panel = SectionPanel("Настройка параметров камеры")
        # Высота как у двух верхних блоков страниц «Рецепты» и «Детекторы».
        panel.setFixedHeight(em(12))

        row = QHBoxLayout()
        row.setSpacing(em(0.45))
        row.addWidget(QLabel("Камера:"))
        self.camera_combo = QComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(10))
        self.camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        row.addWidget(self.camera_combo)

        row.addWidget(QLabel("Настройки:"))
        self.settings_combo = QComboBox()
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
        panel.body.addLayout(row)

        self.parameter_status = muted("")
        self.parameter_status.setWordWrap(True)
        panel.body.addWidget(self.parameter_status)
        panel.body.addStretch(1)
        return panel

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else CameraType.BOTTOM_CAMERA_1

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
            self._set_status(
                "Камера занята на «Главной» странице: выключите поток или анализ",
                "NgText",
            )
            return
        if self._session is not None and self._session_camera == camera:
            return
        self._close_session()

        if self._camera_manager is None:
            self._set_status("Управление камерами недоступно", "NgText")
            self._clear_parameters()
            return

        worker = self._camera_manager.open_camera_settings(
            camera, autostart=False
        )
        if worker is None:
            self._set_status("Камера не подключена", "NgText")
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
        self._set_status("Загрузка параметров камеры…", "Muted")
        self._update_preview_button(False, enabled_button=False)
        self._refresh_settings_combo()
        worker.start()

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
        self._set_status(message, "NgText")

    # ------------------------------------------------------------------
    # Сохранённые настройки камеры
    # ------------------------------------------------------------------
    def _refresh_settings_combo(self, select_name: str | None = None) -> None:
        previous = (
            select_name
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
        settings = self.settings_combo.currentData()
        if not isinstance(settings, CameraSettings):
            QMessageBox.information(
                self,
                self._save_flow.kind.title,
                "Для выбранной камеры ещё нет сохранённых настроек.",
            )
            return
        self.name_edit.setText(settings.name)
        self._apply_settings(settings)

    def _apply_settings(self, settings: CameraSettings) -> None:
        if self._session is None:
            QMessageBox.warning(
                self,
                self._save_flow.kind.title,
                "Камера недоступна для применения настроек.",
            )
            return
        self._set_status("Применение настроек камеры…", "Muted")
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
            QMessageBox.critical(
                self,
                self._save_flow.kind.title,
                f"Не удалось сохранить настройки камеры:\n{exc}",
            )
            return
        self._save_flow.notify_saved(self)
        self._refresh_settings_combo(select_name=name)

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
            self._set_status("Камера недоступна", "NgText")
            self._restore_parameter_value(item, parameter)
            return
        self._set_status(f"Применение параметра «{parameter.name}»…", "Muted")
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
        total = sum(
            1 for parameter in self._parameters
            if parameter.node_type not in ("Category",)
        )
        self._set_status(f"Параметров камеры: {total}", "OkText")
        self._update_preview_button(self._preview_on, enabled_button=True)

    def _on_parameters_applied(
        self, camera: CameraType, rows, message: str
    ) -> None:
        if camera != self._session_camera:
            return
        self._parameters = list(rows)
        self._fill_parameters_table(self._parameters)
        if message:
            self._set_status(message, "NgText")
        else:
            self._set_status("Настройки камеры применены", "OkText")

    def _set_status(self, text: str, kind: str = "Muted") -> None:
        self.parameter_status.setText(text)
        self.parameter_status.setObjectName(kind)
        restyle(self.parameter_status)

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
        panel = SectionPanel("Модуль отбраковки (ПР-205)")

        profile_row = QHBoxLayout()
        profile_row.setSpacing(em(0.45))
        profile_row.addWidget(QLabel("Профиль настроек:"))
        profile_row.addWidget(combo(["settings_1", "settings_2", "settings_3"]))
        profile_row.addWidget(QLabel("Название:"))
        profile_row.addWidget(QLineEdit("Линия 1"), 1)
        profile_row.addWidget(button("Сохранить"))
        panel.body.addLayout(profile_row)

        connection_row = QHBoxLayout()
        connection_row.setSpacing(em(0.45))
        connection_row.addWidget(QLabel("IP-адрес:"))
        connection_row.addWidget(QLineEdit("192.168.1.10"), 1)
        connection_row.addWidget(QLabel("Порт:"))
        connection_row.addWidget(spin(502, 1, 65535))
        self.connect_button = button("Подключиться")
        connection_row.addWidget(self.connect_button)
        self.module_state = muted("Не подключён")
        connection_row.addWidget(self.module_state)
        panel.body.addLayout(connection_row)

        panel.body.addWidget(separator())

        form = form_grid()
        form.addWidget(QLabel("Камера"), 0, 0)
        form.addWidget(combo(CAMERAS), 0, 1)
        form.addWidget(QLabel("Время отбраковки, мс:"), 1, 0)
        form.addWidget(spin(100, 0, 100000), 1, 1)
        form.addWidget(QLabel("Включить отбраковку:"), 2, 0)
        form.addWidget(checkbox("", True), 2, 1, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(QLabel("Включить звуковой сигнал"), 3, 0)
        form.addWidget(checkbox(""), 3, 1, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(QLabel("Расстояние датчик → камера, мм:"), 4, 0)
        form.addWidget(spin(250, 0, 100000), 4, 1)
        form.addWidget(QLabel("Расстояние датчик → отбраковщик, мм:"), 5, 0)
        form.addWidget(spin(450, 0, 100000), 5, 1)
        panel.body.addLayout(form)

        apply_button = button("Применить настройки модуля", "dark")
        apply_button.setMinimumHeight(em(1.9))
        panel.body.addWidget(apply_button)
        panel.body.addStretch(1)

        self.connect_button.clicked.connect(self._toggle_module)
        return panel

    def _toggle_module(self) -> None:
        self._module_connected = not self._module_connected
        self.connect_button.setText("Отключиться" if self._module_connected else "Подключиться")
        self.module_state.setText("Подключён" if self._module_connected else "Не подключён")
        self.module_state.setObjectName("OkText" if self._module_connected else "Muted")
        restyle(self.module_state)
        self.moduleConnected.emit(self._module_connected)

    # ------------------------------------------------------------------
    # Сохранение изображений
    # ------------------------------------------------------------------
    def _build_save_panel(self) -> SectionPanel:
        panel = SectionPanel("Сохранение изображений")
        form = form_grid()

        form.addWidget(QLabel("Камера"), 0, 0)
        form.addWidget(combo(CAMERAS), 0, 1)
        form.addWidget(QLabel("Цикл сохранения кадров:"), 1, 0)
        form.addWidget(spin(100, 0, 100000), 1, 1)
        form.addWidget(QLabel("Какие сохранять"), 2, 0)

        checks = QVBoxLayout()
        checks.setContentsMargins(0, 0, 0, 0)
        checks.setSpacing(em(0.2))
        checks.addWidget(checkbox("Сохранять изображения ОК"))
        checks.addWidget(checkbox("Сохранять изображения NG", True))
        form.addLayout(checks, 2, 1)

        form.addWidget(QLabel("Базовая папка сохранения:"), 3, 0)
        form.addWidget(QLineEdit("D:\\CapWatcher\\Images"), 3, 1)

        panel.body.addLayout(form)
        panel.body.addStretch(1)
        return panel

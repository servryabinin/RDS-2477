"""Вкладка «Главная»: изображения с камер, статусы и результаты инспекции."""
from __future__ import annotations

import logging
from math import ceil

from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from Enums import (
    CAMERA_TYPES,
    CameraType,
    ConnectionStatus,
    DefectStatus,
    StreamState,
)
from Settings import (
    CameraSettingsRepository,
    DetectorSettingsRepository,
    RecipeSettingsRepository,
)
from Settings.detector import DetectorSettings
from Settings.recipe import RecipeSettings
from Enums import DefectType
from Inspection import FramePacket, InspectionCoordinator, StatisticsService
from Inspection.config import CameraInspectionConfig, InspectionConfigSnapshot
from Inspection.models import LidStatus
from ..image_saving_service import ImageSavingService
from ..logging_service import get_log_bridge

from ..assets import pixmap_from_array
from ..camera_service import CameraManager
from ..theme import em
from ..widgets import (
    AssignmentsPanel,
    CameraTile,
    ResultsView,
    SectionPanel,
    StatusTable,
)
from .quick_detectors import QuickDetectorSetup

logger = logging.getLogger("CapWatcher.UI")


class JournalPanel(SectionPanel):
    """Журнал, который сворачивается по нажатию на заголовок."""

    clicked = Signal()

    def __init__(self) -> None:
        super().__init__("Журнал событий")
        self.setObjectName("JournalPanel")
        self.setMouseTracking(True)
        header = self.layout().itemAt(0).widget()
        self.watch_toggle_area(header)

    def watch_toggle_area(self, widget: QWidget) -> None:
        widget.installEventFilter(self)
        widget.setCursor(Qt.CursorShape.PointingHandCursor)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)
            child.setCursor(Qt.CursorShape.PointingHandCursor)

    def eventFilter(self, watched, event):  # noqa: N802 (Qt API)
        if (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.clicked.emit()
            return True
        if event.type() == QEvent.Type.Enter:
            self._set_hovered(True)
        elif event.type() == QEvent.Type.Leave:
            self._set_hovered(
                self.rect().contains(self.mapFromGlobal(QCursor.pos()))
            )
        return super().eventFilter(watched, event)

    def _set_hovered(self, hovered: bool) -> None:
        if self.property("hovered") == hovered:
            return
        self.setProperty("hovered", hovered)
        self.style().unpolish(self)
        self.style().polish(self)

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._set_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._set_hovered(False)
        super().leaveEvent(event)


class JournalToggle(QFrame):
    """Узкая вертикальная кнопка для раскрытия журнала."""

    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("JournalToggle")
        self.setFixedWidth(em(2.4))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        hovered = self.underMouse()
        painter.setBrush(QColor("#EAF1FF" if hovered else "#FFFFFF"))
        painter.setPen(QPen(QColor("#2563EB" if hovered else "#E2E6ED"), 1))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)
        painter.save()
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(-90)
        font = painter.font()
        font.setFamily("Segoe UI")
        font.setPointSize(10)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#004BD7"))
        painter.drawText(
            QRectF(
                -self.height() / 2,
                -self.width() / 2,
                self.height(),
                self.width(),
            ),
            Qt.AlignmentFlag.AlignCenter,
            "Журнал событий",
        )
        painter.restore()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class CameraGridScrollArea(QScrollArea):
    """Показывает три ряда камер; следующие ряды доступны прокруткой."""

    def __init__(self, content: QWidget, row_count: int, parent=None) -> None:
        super().__init__(parent)
        self.content = content
        self.row_count = max(1, row_count)
        self.row_gap = em(0.45)
        self._expanded = False
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.viewport().setStyleSheet("background: #FFFFFF;")
        self.content.setObjectName("CameraGridContent")
        self.content.setStyleSheet("background: #FFFFFF;")
        self.setWidget(content)
        self._update_content_height()

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._update_content_height()

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        self.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            if expanded
            else Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._update_content_height()

    def _update_content_height(self) -> None:
        if self._expanded:
            minimum_height = max(1, self.viewport().height())
        else:
            viewport_height = max(self.viewport().height(), em(24.0))
            visible_rows = min(3, self.row_count)
            visible_gaps = max(0, visible_rows - 1) * self.row_gap
            row_height = max(
                em(8.0), (viewport_height - visible_gaps) / visible_rows
            )
            minimum_height = ceil(
                self.row_count * row_height
                + max(0, self.row_count - 1) * self.row_gap
            )
        if self.content.minimumHeight() != minimum_height:
            self.content.setMinimumHeight(minimum_height)


class HomePage(QWidget):
    """Главный экран макета."""

    streamsChanged = Signal(int)
    cameraStateChanged = Signal(object)

    def __init__(
        self,
        camera_manager: CameraManager,
        local_config=None,
        parent=None,
        image_saving_service: ImageSavingService | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        self.cameras = camera_manager
        self.local_config = local_config
        self.camera_labels = [camera.label for camera in CAMERA_TYPES]
        self.camera_rows = max(1, (len(CAMERA_TYPES) + 1) // 2)
        self.image_saving_service = image_saving_service or ImageSavingService()
        self.active_module = None
        self.coordinator = InspectionCoordinator(self)
        self.coordinator.cameraResultReady.connect(self._on_camera_result)
        self.coordinator.lidResultReady.connect(self._on_lid_result)
        self.coordinator.errorRaised.connect(self._append_error)
        self.statistics = StatisticsService()
        self._quality_register_warning_logged = False
        self._inspection_config_snapshot = InspectionConfigSnapshot({})

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Слева — сетка камер, прокручиваемая при нехватке высоты.
        # ------------------------------------------------------------------
        images_panel = SectionPanel("Изображения с камер")
        camera_grid = QGridLayout()
        camera_grid.setContentsMargins(0, 0, 0, 0)
        camera_grid.setHorizontalSpacing(em(0.45))
        camera_grid.setVerticalSpacing(em(0.45))

        self.tiles: list[CameraTile] = []
        self.camera_grid = camera_grid
        self._expanded_camera: CameraType | None = None
        for index, camera in enumerate(CAMERA_TYPES):
            tile = CameraTile(camera, self.cameras.config.serial_for(camera))
            tile.clicked.connect(self._toggle_camera_expansion)
            tile.streamChanged.connect(
                lambda enabled, row=index: self._on_stream_changed(row, enabled)
            )
            tile.analysisChanged.connect(
                lambda _enabled, row=index: self._on_analysis_changed(row)
            )
            camera_grid.addWidget(tile, index // 2, index % 2)
            self.tiles.append(tile)

        for column in range(2):
            camera_grid.setColumnStretch(column, 1)
        for row in range(self.camera_rows):
            camera_grid.setRowStretch(row, 1)
        camera_grid_content = QWidget()
        camera_grid_content.setLayout(camera_grid)
        camera_scroll = CameraGridScrollArea(camera_grid_content, self.camera_rows)
        camera_scroll.setObjectName("CameraGridScroll")
        self.camera_scroll = camera_scroll
        images_panel.body.addWidget(camera_scroll, 1)

        # ------------------------------------------------------------------
        # Справа — статусы, результаты и нижний ряд
        # ------------------------------------------------------------------
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(em(0.45))

        status_row = QWidget()
        status_row_layout = QHBoxLayout(status_row)
        status_row_layout.setContentsMargins(0, 0, 0, 0)
        status_row_layout.setSpacing(em(0.45))

        status_panel = SectionPanel("Статусы оборудования")
        status_rows = [
            (camera.label, ConnectionStatus.DISCONNECTED.value, StreamState.STOPPED.value)
            for camera in CAMERA_TYPES
        ] + [("Модуль отбраковки (ПР-205)", "Не подключён", "—")]
        self.status_table = StatusTable(status_rows)
        status_panel.body.addWidget(self.status_table, 1)
        status_row_layout.addWidget(status_panel, 3)

        quick_panel = SectionPanel("Быстрая настройка детекторов по камерам")
        self.quick_setup_panel = quick_panel
        status_row_layout.addWidget(quick_panel, 2)

        status_row.setFixedHeight(em(18))
        right_layout.addWidget(status_row, 1)

        results_panel = SectionPanel("Результаты инспекции")
        self.results_tabs = QTabWidget()
        self.results_tabs.setObjectName("CompactTabs")
        self.results_tabs.setDocumentMode(True)
        self.results_tabs.setUsesScrollButtons(True)
        self.results_views: dict[str, ResultsView] = {}
        self.results_tabs.addTab(ResultsView("по всем камерам"), "Общие")
        for camera in self.camera_labels:
            view = ResultsView(camera, allow_defect_toggles=True)
            view.defect_table.defectToggled.connect(
                lambda defect, checked, name=camera: self._on_defect_toggled(
                    name, defect, checked
                )
            )
            self.results_views[camera] = view
            self.results_tabs.addTab(view, camera)
        results_panel.body.addWidget(self.results_tabs, 1)
        right_layout.addWidget(results_panel, 1)

        bottom = QWidget()
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(em(0.45))

        log_panel = JournalPanel()
        self.log_panel = log_panel
        self.log = QPlainTextEdit()
        self.log.setObjectName("Log")
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("События системы появятся здесь…")
        self.log.document().setMaximumBlockCount(2_000)
        self.log_bridge = get_log_bridge()
        self.log_bridge.messageReady.connect(self._append_log_record)
        for message in self.log_bridge.history():
            self._append_log_record(message)
        log_panel.body.addWidget(self.log, 1)
        log_panel.watch_toggle_area(self.log)

        assignments_panel = SectionPanel("Управление инспекцией")
        self.assignments_panel = assignments_panel
        self.assignments = AssignmentsPanel(self.camera_labels)
        assignments_panel.body.addWidget(self.assignments, 1)
        bottom_layout.addWidget(assignments_panel, 3)
        bottom_layout.addWidget(log_panel, 2)
        self.journal_toggle = JournalToggle()
        bottom_layout.addWidget(self.journal_toggle, 0)
        self._bottom_layout = bottom_layout
        self._journal_expanded = False
        log_panel.setVisible(False)
        self._bottom_layout.setStretch(0, 1)
        log_panel.clicked.connect(self._toggle_journal)
        self.journal_toggle.clicked.connect(self._toggle_journal)
        log_panel.setCursor(Qt.CursorShape.PointingHandCursor)
        log_panel.layout().itemAt(0).widget().setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        right_layout.addWidget(bottom, 1)

        layout.addWidget(images_panel, 45)
        layout.addWidget(right, 55)

        self.recipe_repo = RecipeSettingsRepository()
        self.detector_repo = DetectorSettingsRepository()
        self.camera_settings_repo = CameraSettingsRepository()
        self.recipe_repo.ensure()
        self.detector_repo.ensure()
        self.camera_settings_repo.ensure()
        self.refresh_assignments()

        self.quick_setup = QuickDetectorSetup(
            self.detector_repo, self.get_selected_detector_name
        )
        quick_panel.body.addWidget(self.quick_setup, 1)
        self.assignments.selectionChanged.connect(self.quick_setup.refresh)
        self.assignments.selectionChanged.connect(self._save_assignments)
        self.assignments.selectionChanged.connect(self._reload_inspection_configs)
        self._reload_inspection_configs()
        self.quick_setup.settingsSaved.connect(self._on_quick_detector_saved)

        # Глобальные кнопки управляют всеми камерами.
        self.assignments.startAll.connect(self.start_all_streams)
        self.assignments.stopAll.connect(self.stop_all_streams)
        self.assignments.analysisAllOn.connect(self.enable_all_analysis)
        self.assignments.analysisAllOff.connect(self.disable_all_analysis)
        self.assignments.outputChanged.connect(self._on_output_mode_changed)

        # Реальное подключение камер (MVS SDK) и кадры в пикчер-боксы.
        self.cameras.frameReady.connect(self._on_frame)
        self.cameras.frameCaptured.connect(self._on_analysis_frame)
        self.cameras.connectionChanged.connect(self._on_connection_changed)
        self.cameras.streamFailed.connect(self._on_stream_failed)
        self.cameras.settingsLockChanged.connect(self._on_settings_lock_changed)
        self.cameras.refresh()
        self._sync_controls()

    # ------------------------------------------------------------------
    # Управление
    # ------------------------------------------------------------------
    @staticmethod
    def _row_for(camera: CameraType) -> int:
        return list(CAMERA_TYPES).index(camera)

    def _append_log(self, message: str) -> None:
        logger.info("%s", message)

    def _append_warning(self, message: str) -> None:
        logger.warning("%s", message)

    def _append_error(self, message: str) -> None:
        logger.error("%s", message)

    def _append_log_record(self, message: str) -> None:
        self.log.appendPlainText(message)

    def _toggle_journal(self) -> None:
        self._journal_expanded = not self._journal_expanded
        self.log_panel.setVisible(self._journal_expanded)
        self.journal_toggle.setVisible(not self._journal_expanded)
        self._bottom_layout.setStretch(0, 3 if self._journal_expanded else 1)
        self._bottom_layout.setStretch(1, 2)

    def _toggle_camera_expansion(self, camera: CameraType) -> None:
        if self._expanded_camera == camera:
            for tile in self.tiles:
                self.camera_grid.removeWidget(tile)
                tile.set_expanded(False)
                tile.setVisible(True)
            for index, tile in enumerate(self.tiles):
                self.camera_grid.addWidget(tile, index // 2, index % 2)
            for column in range(2):
                self.camera_grid.setColumnStretch(column, 1)
            for row in range(self.camera_rows):
                self.camera_grid.setRowStretch(row, 1)
            self._expanded_camera = None
            self.camera_scroll.set_expanded(False)
            return

        selected = self.tiles[self._row_for(camera)]
        for tile in self.tiles:
            self.camera_grid.removeWidget(tile)
            tile.set_expanded(tile is selected)
            tile.setVisible(tile is selected)
        self.camera_grid.addWidget(selected, 0, 0, self.camera_rows, 2)
        self.camera_grid.setColumnStretch(0, 1)
        self.camera_grid.setColumnStretch(1, 0)
        for row in range(self.camera_rows):
            self.camera_grid.setRowStretch(row, 1)
        self._expanded_camera = camera
        self.camera_scroll.set_expanded(True)

    def _on_output_mode_changed(self, row: int, mode: str) -> None:
        if 0 <= row < len(CAMERA_TYPES):
            self._append_log(
                f"{CAMERA_TYPES[row].label}: выбран вывод изображений «{mode}»"
            )
        if (
            mode != "Все"
            and 0 <= row < len(self.tiles)
            and self.tiles[row].is_analysis_on()
        ):
            self.tiles[row].image.clear_image()

    def _on_frame(self, camera: CameraType, image) -> None:
        row = self._row_for(camera)
        if (
            self.tiles[row].is_analysis_on()
            and self.assignments.get_selected_output_mode(row) != "Все"
        ):
            return
        self.tiles[row].image.setSourcePixmap(pixmap_from_array(image))

    def save_inspection_image(
        self, camera: CameraType, image, category: str, defects=()
    ) -> list:
        """Точка сохранения классифицированного кадра из логики инспекции."""
        return self.image_saving_service.save_inspection_image(
            camera, image, category, defects=defects
        )

    def _on_connection_changed(
        self, camera: CameraType, status: ConnectionStatus
    ) -> None:
        row = self._row_for(camera)
        self._update_camera_status(row)
        state = "подключена" if status is ConnectionStatus.CONNECTED else "отключена"
        self._append_log(f"{camera.label}: камера {state}")
        self._sync_controls()
        self.cameraStateChanged.emit(camera)

    def _on_settings_lock_changed(self, camera: CameraType, locked: bool) -> None:
        """Блокирует камеру на «Главной», пока её занимает страница настроек."""
        try:
            row = self._row_for(camera)
        except ValueError:
            return
        self.tiles[row].set_external_lock(locked)
        self._sync_controls()

    def is_camera_busy(self, camera: CameraType) -> bool:
        """Включён ли для камеры поток или анализ на «Главной»."""
        try:
            tile = self.tiles[self._row_for(camera)]
        except (ValueError, IndexError):
            return False
        return tile.is_streaming() or tile.is_analysis_on()

    def _on_stream_changed(self, row: int, enabled: bool) -> None:
        camera = CAMERA_TYPES[row]
        if enabled:
            if not self.cameras.start_stream(camera):
                tile = self.tiles[row]
                tile.blockSignals(True)
                tile.set_stream(False)
                tile.blockSignals(False)
                self._update_camera_status(row)
                self.streamsChanged.emit(self.active_streams())
                self._sync_controls()
                self.cameraStateChanged.emit(camera)
                return
            self._append_log(f"{camera.label}: поток запущен")
        else:
            self.cameras.stop_stream(camera)
            self._append_log(f"{camera.label}: поток остановлен")
        self._update_camera_status(row)
        self.streamsChanged.emit(self.active_streams())
        self._sync_controls()
        self.cameraStateChanged.emit(camera)

    def _on_analysis_changed(self, row: int) -> None:
        camera = CAMERA_TYPES[row]
        enabled = self.tiles[row].is_analysis_on()
        self.coordinator.set_active(camera, enabled)
        if enabled:
            self._load_inspection_config(camera)
        if enabled and not self.tiles[row].is_streaming():
            self._append_log(f"{camera.label}: анализ ожидает запуска потока")
        elif enabled:
            self._append_log(f"{camera.label}: анализ включён")
        else:
            self._append_log(f"{camera.label}: анализ выключен")
        self._update_camera_status(row)
        self._sync_controls()
        self.cameraStateChanged.emit(CAMERA_TYPES[row])

    def _on_defect_toggled(self, camera: str, defect: str, enabled: bool) -> None:
        action = "включена" if enabled else "выключена"
        self._append_log(f"{camera}: обработка дефекта «{defect}» {action}")
        camera_type = next((item for item in CAMERA_TYPES if item.label == camera), None)
        if camera_type is not None:
            self._load_inspection_config(camera_type)

    def _on_quick_detector_saved(self, camera: CameraType, _name: str) -> None:
        self._append_log(
            f"{camera.label}: быстрая настройка детекторов обновлена"
        )
        self._load_inspection_config(camera)

    def enabled_defects(self, camera: str) -> set[str]:
        """Дефекты, обработка которых включена для указанной камеры."""
        view = self.results_views.get(camera)
        return set() if view is None else view.defect_table.enabled_defects()

    def _on_analysis_frame(self, camera, image, _sequence: int, _timestamp_ns: int) -> None:
        row = self._row_for(camera)
        if not self.tiles[row].is_analysis_on():
            return
        try:
            config = self._inspection_config_snapshot.for_camera(camera)
        except KeyError:
            self._load_inspection_config(camera)
            config = self._inspection_config_snapshot.for_camera(camera)
        packet = FramePacket(camera, image.copy(), _sequence, _timestamp_ns)
        self.coordinator.submit(packet, config)

    def _load_inspection_config(self, camera: CameraType) -> None:
        recipe_name = self.get_selected_recipe_name(camera)
        detector_name = self.get_selected_detector_name(camera)
        try:
            recipe = self.recipe_repo.load(camera, recipe_name) if recipe_name else RecipeSettings(camera_type=camera)
        except (OSError, ValueError, TypeError):
            recipe = RecipeSettings(camera_type=camera)
        try:
            detector = self.detector_repo.load(camera, detector_name) if detector_name else DetectorSettings(camera_type=camera)
        except (OSError, ValueError, TypeError):
            detector = DetectorSettings(camera_type=camera)
        enabled_names = self.enabled_defects(camera.label)
        enabled = frozenset(
            defect for defect in DefectType if defect.label in enabled_names
        )
        cameras = dict(self._inspection_config_snapshot.cameras)
        cameras[camera] = CameraInspectionConfig(recipe, detector, enabled)
        self._inspection_config_snapshot = InspectionConfigSnapshot(cameras)

    def _reload_inspection_configs(self) -> None:
        for camera in CAMERA_TYPES:
            self._load_inspection_config(camera)

    def _on_camera_result(self, result) -> None:
        self.statistics.record_camera(result)
        self._update_camera_statistics(result.camera)
        self._update_global_defect_statistics()
        category = "NG" if result.is_ng else "OK"
        defects = tuple(
            check.defect
            for check in result.checks.values()
            if check.status is DefectStatus.NG
        )
        try:
            self.save_inspection_image(
                result.camera, result.image, category, defects
            )
        except OSError as exc:
            self._append_error(
                f"{result.camera.label}: не удалось сохранить исходный кадр: {exc}"
            )
        if result.error:
            self._append_error(
                f"{result.camera.label}, кадр {result.lid_id}: {result.error}"
            )
        row = self._row_for(result.camera)
        mode = self.assignments.get_selected_output_mode(row)
        show_result = (
            not self.tiles[row].is_analysis_on()
            or mode == "Все"
            or (mode == "Только NG" and result.is_ng)
            or (mode == "Только OK" and not result.is_ng)
        )
        if show_result:
            self.tiles[row].image.setSourcePixmap(pixmap_from_array(result.annotated_image))
        else:
            self.tiles[row].image.clear_image()

    def _update_camera_statistics(self, camera: CameraType) -> None:
        stats = self.statistics.cameras[camera]
        view = self.results_views[camera.label]
        for row, value in enumerate((
            str(stats.total), str(stats.ok), str(stats.ng),
            "—",
            f"{100 * stats.ok / stats.total if stats.total else 0:.1f}",
            f"{100 * stats.ng / stats.total if stats.total else 0:.1f}",
            f"{stats.processing_ms:.1f} ms",
        )):
            view.general_table.set_value(row, value)
        for defect in DefectType:
            attempts = stats.defect_attempts[defect]
            view.defect_table.set_defect_stats(
                defect.label, stats.defect_counts[defect], stats.defect_times_ms[defect],
                100 * stats.defect_counts[defect] / attempts if attempts else 0,
            )

    def _update_global_defect_statistics(self) -> None:
        table = self.results_tabs.widget(0).defect_table
        stats = self.statistics.overall
        for defect in DefectType:
            attempts = stats.defect_attempts[defect]
            table.set_defect_stats(
                defect.label, stats.defect_counts[defect],
                stats.defect_times_ms[defect],
                100 * stats.defect_counts[defect] / attempts if attempts else 0,
            )

    def _on_lid_result(self, result) -> None:
        self.statistics.record_lid(result)
        self._update_global_defect_statistics()
        accepted = result.quality_code == 1
        overall = self.statistics.overall
        total = overall.lids_total
        common = self.results_tabs.widget(0).general_table
        for row, value in enumerate((
            str(total), str(overall.lids_ok), str(overall.lids_ng),
            str(overall.lids_incomplete),
            f"{100 * overall.lids_ok / total if total else 0:.1f}",
            f"{100 * overall.lids_ng / total if total else 0:.1f}",
            f"{overall.lid_processing_ms:.1f} ms",
        )):
            common.set_value(row, value)
        if result.quality_output_enabled and result.quality_code in (1, 2):
            module = self.active_module
            module_settings = getattr(module, "settings", None)
            if module is not None and module.connected and module_settings and module_settings.quality_register > 0:
                future = self.coordinator.submit_background(
                    module.write_quality_code, result.quality_code
                )
                future.add_done_callback(
                    lambda completed, lid_id=result.lid_id, code=result.quality_code:
                    self._on_quality_write_finished(completed, lid_id, code)
                )
            elif not self._quality_register_warning_logged:
                self._append_warning(
                    "Код качества не отправлен: подключите модуль и задайте регистр качества в его профиле"
                )
                self._quality_register_warning_logged = True
        incomplete = result.status is LidStatus.INCOMPLETE
        state = "НЕПОЛНАЯ" if incomplete else "OK" if accepted else "NG"
        details = ""
        if incomplete:
            missing = sorted(
                camera.label
                for camera in result.expected_cameras - result.cameras.keys()
            )
            details = "; неполный набор кадров"
            if missing:
                details += "; не получены: " + ", ".join(missing)
        camera_summaries = []
        for camera_result in result.cameras.values():
            camera_state = "NG" if camera_result.is_ng else "OK"
            defect_names = [
                check.defect.label
                for check in camera_result.checks.values()
                if check.status is DefectStatus.NG
            ]
            camera_detail = f"{camera_result.camera.label}: {camera_state}"
            if defect_names:
                camera_detail += f" ({', '.join(defect_names)})"
            elif camera_result.error:
                camera_detail += f" ({camera_result.error})"
            camera_summaries.append(camera_detail)
        if camera_summaries:
            details += "; " + "; ".join(camera_summaries)
        self._append_log(
            f"Крышка {result.lid_id}: {state}; обработка камер {result.processing_sum_ms:.1f} ms; "
            f"цикл {result.elapsed_ms:.1f} ms{details}"
        )

    def _on_quality_write_finished(self, future, lid_id: int, code: int) -> None:
        try:
            future.result()
        except Exception as exc:  # noqa: BLE001
            self.coordinator.errorRaised.emit(
                f"Крышка {lid_id}: ошибка отправки качества в модуль: {exc}"
            )
        else:
            logger.info("Крышка %s: код качества %s записан в модуль", lid_id, code)

    def _on_stream_failed(self, camera: CameraType, message: str) -> None:
        row = self._row_for(camera)
        self._append_error(f"{camera.label}: {message}")
        tile = self.tiles[row]
        if tile.is_streaming():
            tile.blockSignals(True)
            tile.set_stream(False)
            tile.blockSignals(False)
        self._update_camera_status(row)
        self.streamsChanged.emit(self.active_streams())
        self._sync_controls()
        self.cameraStateChanged.emit(camera)

    def _sync_controls(self) -> None:
        total = len(self.tiles)
        connected = sum(
            1
            for tile in self.tiles
            if self.cameras.connection_status(tile.camera)
            is ConnectionStatus.CONNECTED
            and not tile.is_locked()
        )
        streaming = sum(1 for tile in self.tiles if tile.is_streaming())
        analysis_on = sum(1 for tile in self.tiles if tile.is_analysis_on())
        self.assignments.update_inspection_controls(
            total=total,
            connected=connected,
            streaming=streaming,
            analysis_on=analysis_on,
        )

    def _update_camera_status(self, row: int) -> None:
        camera = CAMERA_TYPES[row]
        tile = self.tiles[row]
        status = self.cameras.connection_status(camera)
        state = CameraManager.stream_state(
            tile.is_streaming(), tile.is_analysis_on()
        )
        self.status_table.set_row(row, status.value, state.value)

    def active_streams(self) -> int:
        return sum(1 for tile in self.tiles if tile.is_streaming())

    def set_module_connected(self, connected: bool) -> None:
        self.status_table.set_row(
            len(CAMERA_TYPES),
            "Подключён" if connected else "Не подключён",
            "—",
        )

    def set_module_type(self, module_type: str) -> None:
        self.status_table.set_equipment_name(len(CAMERA_TYPES), module_type)

    def set_active_module(self, module) -> None:
        self.active_module = module
        if module is not None:
            self.set_module_type(module.module_type)

    def start_all_streams(self) -> None:
        if self.active_streams() == 0:
            self.coordinator.reset_association()
        for tile in self.tiles:
            if (
                not tile.is_streaming()
                and not tile.is_locked()
                and self.cameras.connection_status(tile.camera)
                is ConnectionStatus.CONNECTED
            ):
                tile.set_stream(True)

    def stop_all_streams(self) -> None:
        for tile in self.tiles:
            if tile.is_streaming():
                tile.set_stream(False)

    def enable_all_analysis(self) -> None:
        for tile in self.tiles:
            if (
                tile.is_streaming()
                and not tile.is_analysis_on()
                and not tile.is_locked()
            ):
                tile.set_analysis(True)

    def disable_all_analysis(self) -> None:
        for tile in self.tiles:
            if tile.is_analysis_on():
                tile.set_analysis(False)

    # ------------------------------------------------------------------
    # Назначения рецептов/детекторов
    # ------------------------------------------------------------------
    def refresh_assignments(self) -> None:
        for row, camera in enumerate(CAMERA_TYPES):
            recipe_names = [r.name for r in self.recipe_repo.list_for_camera(camera)]
            detector_names = [d.name for d in self.detector_repo.list_for_camera(camera)]
            camera_names = [
                settings.name
                for settings in self.camera_settings_repo.list_for_camera(camera)
            ]
            selected = (
                self.local_config.selection_for(camera, "recipe")
                if self.local_config
                else None
            )
            self.assignments.set_recipe_options(row, recipe_names, selected)
            selected = (
                self.local_config.selection_for(camera, "detector")
                if self.local_config
                else None
            )
            self.assignments.set_detector_options(row, detector_names, selected)
            selected = (
                self.local_config.selection_for(camera, "camera")
                if self.local_config
                else None
            )
            self.assignments.set_camera_setting_options(row, camera_names, selected)

    def _save_assignments(self) -> None:
        if self.local_config is None:
            return
        for row, camera in enumerate(CAMERA_TYPES):
            selected = {
                "recipe": self.assignments.get_selected_recipe_name(row),
                "detector": self.assignments.get_selected_detector_name(row),
                "camera": self.assignments.get_selected_camera_setting_name(row),
            }
            captions = {
                "recipe": "рецепт",
                "detector": "настройки детектора",
                "camera": "настройки камеры",
            }
            for kind, name in selected.items():
                if self.local_config.selection_for(camera, kind) != name:
                    self._append_log(
                        f"{camera.label}: выбраны {captions[kind]} «{name or 'не выбраны'}»"
                    )
            self.local_config.set_selections(camera, selected)

    def get_selected_recipe_name(self, camera_type: CameraType) -> str | None:
        try:
            row = list(CAMERA_TYPES).index(camera_type)
        except ValueError:
            return None
        return self.assignments.get_selected_recipe_name(row)

    def get_selected_detector_name(self, camera_type: CameraType) -> str | None:
        try:
            row = list(CAMERA_TYPES).index(camera_type)
        except ValueError:
            return None
        return self.assignments.get_selected_detector_name(row)

    def get_selected_detector(self, camera_type: CameraType):
        name = self.get_selected_detector_name(camera_type)
        if not name:
            return None
        try:
            return self.detector_repo.load(camera_type, name)
        except Exception:
            return None

    def get_selected_recipe(self, camera_type: CameraType):
        name = self.get_selected_recipe_name(camera_type)
        if not name:
            return None
        try:
            return self.recipe_repo.load(camera_type, name)
        except Exception:
            return None

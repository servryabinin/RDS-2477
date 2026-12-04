"""Вкладка «Главная»: изображения с камер, статусы и результаты инспекции."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from Settings import (
    CAMERA_TYPES,
    CameraType,
    DetectorSettingsRepository,
    RecipeSettingsRepository,
)

from ..theme import em
from ..widgets import (
    AssignmentsPanel,
    CameraTile,
    ResultsView,
    SectionPanel,
    StatusTable,
)
from .quick_detectors import QuickDetectorSetup

CAMERAS = [camera.label for camera in CAMERA_TYPES]

# Верхние камеры смотрят на крышку сверху, боковые — сбоку.
CAMERA_IMAGES = [
    "bottom.jpg",
    "bottom.jpg",
    "front.jpg",
    "front.jpg",
    "front.jpg",
    "front.jpg",
]

STATUS_ROWS = [
    (camera, "Отключена", "Поток выключен") for camera in CAMERAS
] + [
    ("Модуль отбраковки (ПР-205)", "Не подключён", "—"),
]


class _RightColumn(QWidget):
    """Делит правую колонку между статусами, результатами и журналом."""

    def __init__(self, spacing: int, parent=None) -> None:
        super().__init__(parent)
        self._spacing = spacing
        self._sections: tuple[QWidget, QWidget, QWidget] | None = None

    def set_sections(
        self, status: QWidget, results: QWidget, bottom: QWidget
    ) -> None:
        self._sections = (status, results, bottom)
        status.setMinimumHeight(em(25))
        self._apply()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply()

    def _apply(self) -> None:
        if self._sections is None:
            return
        status, results, bottom = self._sections
        usable = self.height() - self._spacing * 2
        if usable <= 0:
            return

        results_max = max(
            round(usable * 0.24), results.minimumSizeHint().height()
        )
        bottom_max = max(round(usable * 0.23), bottom.minimumSizeHint().height())
        overflow = em(25) + results_max + bottom_max - usable
        if overflow > 0:
            bottom_max = max(bottom.minimumSizeHint().height(), bottom_max - overflow)
        results.setMaximumHeight(results_max)
        bottom.setMaximumHeight(bottom_max)


class HomePage(QWidget):
    """Главный экран макета."""

    streamsChanged = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(em(0.45))

        # ------------------------------------------------------------------
        # Слева — сетка изображений с камер (2 колонки × 3 ряда)
        # ------------------------------------------------------------------
        images_panel = SectionPanel("Изображения с камер")
        camera_grid = QGridLayout()
        camera_grid.setContentsMargins(0, 0, 0, 0)
        camera_grid.setHorizontalSpacing(em(0.45))
        camera_grid.setVerticalSpacing(em(0.45))

        self.tiles: list[CameraTile] = []
        for index, (camera, image_name) in enumerate(zip(CAMERAS, CAMERA_IMAGES)):
            tile = CameraTile(camera, image_name)
            tile.streamChanged.connect(self._emit_streams)
            tile.streamChanged.connect(
                lambda _enabled, row=index: self._update_camera_status(row)
            )
            tile.analysisChanged.connect(
                lambda _enabled, row=index: self._update_camera_status(row)
            )
            tile.analysisChanged.connect(lambda _enabled: self._sync_controls())
            camera_grid.addWidget(tile, index // 2, index % 2)
            self.tiles.append(tile)

        for column in range(2):
            camera_grid.setColumnStretch(column, 1)
        for row in range(3):
            camera_grid.setRowStretch(row, 1)
        images_panel.body.addLayout(camera_grid)

        # ------------------------------------------------------------------
        # Справа — статусы, результаты и нижний ряд
        # ------------------------------------------------------------------
        right = _RightColumn(em(0.45))
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(em(0.45))

        status_row = QWidget()
        status_row_layout = QHBoxLayout(status_row)
        status_row_layout.setContentsMargins(0, 0, 0, 0)
        status_row_layout.setSpacing(em(0.45))

        status_panel = SectionPanel("Статусы оборудования")
        self.status_table = StatusTable(STATUS_ROWS)
        status_panel.body.addWidget(self.status_table, 1)
        status_row_layout.addWidget(status_panel, 1)

        quick_panel = SectionPanel("Быстрая настройка детекторов по камерам")
        self.quick_setup_panel = quick_panel
        status_row_layout.addWidget(quick_panel, 1)

        right_layout.addWidget(status_row, 47)

        results_panel = SectionPanel("Результаты инспекции")
        self.results_tabs = QTabWidget()
        self.results_tabs.setObjectName("CompactTabs")
        self.results_tabs.setDocumentMode(True)
        self.results_tabs.setUsesScrollButtons(True)
        self.results_tabs.addTab(ResultsView("по всем камерам"), "Общие")
        for camera in CAMERAS:
            self.results_tabs.addTab(ResultsView(camera), camera)
        results_panel.body.addWidget(self.results_tabs, 1)
        right_layout.addWidget(results_panel, 27)

        bottom = QWidget()
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(em(0.45))

        log_panel = SectionPanel("Журнал событий")
        self.log = QPlainTextEdit()
        self.log.setObjectName("Log")
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("События системы появятся здесь…")
        log_panel.body.addWidget(self.log, 1)
        bottom_layout.addWidget(log_panel, 1)

        assignments_panel = SectionPanel("Управление инспекцией")
        self.assignments = AssignmentsPanel(CAMERAS)
        assignments_panel.body.addWidget(self.assignments, 1)
        bottom_layout.addWidget(assignments_panel, 1)

        right_layout.addWidget(bottom, 26)

        right.set_sections(status_row, results_panel, bottom)

        layout.addWidget(images_panel, 45)
        layout.addWidget(right, 55)

        self.recipe_repo = RecipeSettingsRepository()
        self.detector_repo = DetectorSettingsRepository()
        self.recipe_repo.ensure()
        self.detector_repo.ensure()
        self.refresh_assignments()

        self.quick_setup = QuickDetectorSetup(
            self.detector_repo, self.get_selected_detector_name
        )
        quick_panel.body.addWidget(self.quick_setup, 1)
        self.assignments.selectionChanged.connect(self.quick_setup.refresh)

        # Глобальные кнопки управляют всеми камерами.
        self.assignments.startAll.connect(self.start_all_streams)
        self.assignments.stopAll.connect(self.stop_all_streams)
        self.assignments.analysisAllOn.connect(self.enable_all_analysis)
        self.assignments.analysisAllOff.connect(self.disable_all_analysis)

    # ------------------------------------------------------------------
    # Управление
    # ------------------------------------------------------------------
    def _emit_streams(self, _enabled: bool) -> None:
        self.streamsChanged.emit(self.active_streams())
        self._sync_controls()

    def _sync_controls(self) -> None:
        self.assignments.set_streams_state(
            all(tile.is_streaming() for tile in self.tiles)
        )
        self.assignments.set_analysis_state(
            all(tile.is_analysis_on() for tile in self.tiles)
        )

    def _update_camera_status(self, row: int) -> None:
        tile = self.tiles[row]
        if tile.is_analysis_on():
            state = "Анализ"
        elif tile.is_streaming():
            state = "Поток включён"
        else:
            state = "Поток выключен"
        self.status_table.set_row(
            row,
            "Включена" if tile.is_streaming() else "Отключена",
            state,
        )

    def active_streams(self) -> int:
        return sum(1 for tile in self.tiles if tile.is_streaming())

    def set_module_connected(self, connected: bool) -> None:
        self.status_table.set_row(
            len(CAMERAS),
            "Подключён" if connected else "Не подключён",
            "—",
        )

    def start_all_streams(self) -> None:
        for tile in self.tiles:
            tile.set_stream(True)

    def stop_all_streams(self) -> None:
        for tile in self.tiles:
            tile.set_stream(False)

    def enable_all_analysis(self) -> None:
        for tile in self.tiles:
            tile.set_analysis(True)

    def disable_all_analysis(self) -> None:
        for tile in self.tiles:
            tile.set_analysis(False)

    # ------------------------------------------------------------------
    # Назначения рецептов/детекторов
    # ------------------------------------------------------------------
    def refresh_assignments(self) -> None:
        for row, camera in enumerate(CAMERA_TYPES):
            recipe_names = [r.name for r in self.recipe_repo.list_for_camera(camera)]
            detector_names = [d.name for d in self.detector_repo.list_for_camera(camera)]
            self.assignments.set_recipe_options(row, recipe_names)
            self.assignments.set_detector_options(row, detector_names)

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

    def get_selected_recipe(self, camera_type: CameraType):
        name = self.get_selected_recipe_name(camera_type)
        if not name:
            return None
        try:
            return self.recipe_repo.load(camera_type, name)
        except Exception:
            return None

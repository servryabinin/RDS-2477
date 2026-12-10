"""Вкладка «Детекторы»: кнопки запуска окон настройки детекторов и общий результат."""
from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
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

from ImageProcessing.ContourProcessor import CapContourUtils
from ImageProcessing.DefectProcessor import (
    CapInclusionDefectUtils,
    CapObloyDefectUtils,
    CapOvalityDefectUtils,
    CapPaintDefectUtils,
    CapUnderfillDefectUtils,
)

from Settings import (
    DefectType,
    DEFAULT_CAMERA,
    CAMERA_TYPES,
    DETECTOR_SETTINGS_KIND,
    CameraType,
    DetectorSettings,
    DetectorSettingsRepository,
    SettingsSaveFlow,
)

from ..assets import ASSETS_DIR, AspectImage, pixmap_from_array
from ..theme import NG_COLOR, OK_COLOR, em
from ..widgets import PageTopBar, SectionPanel, WheelSafeComboBox, button, caption
from .detector_dialogs import InclusionDialog, InpaintDialog, ObloyDialog, OvalityDialog, UnderfillDialog

logger = logging.getLogger("CapWatcher.Detectors")


class DetectorsPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")

        self._home = None
        self._suspend = False
        self._last_dir = str(ASSETS_DIR)
        self._camera_manager = None
        self._camera_request = None
        self.source_bgr: np.ndarray | None = None
        self.detectors_repo = DetectorSettingsRepository()
        self.detectors_repo.ensure()
        self._save_flow = SettingsSaveFlow(DETECTOR_SETTINGS_KIND)
        self.current_settings = DetectorSettings()
        self._quick_dirty = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(em(0.45))

        # Top bar
        top = PageTopBar("Настройка детекторов дефектов по камерам")
        top.controls.addWidget(QLabel("Камера:"))
        self.camera_combo = WheelSafeComboBox()
        self.camera_combo.setObjectName("WhiteCombo")
        for camera in CAMERA_TYPES:
            self.camera_combo.addItem(camera.label, camera)
        self.camera_combo.setMinimumWidth(em(11))
        self.camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        top.controls.addWidget(self.camera_combo)

        top.controls.addWidget(QLabel("Настройки детектора:"))
        self.detector_combo = WheelSafeComboBox()
        self.detector_combo.setObjectName("WhiteCombo")
        self.detector_combo.setMinimumWidth(em(11))
        self.detector_combo.currentIndexChanged.connect(self._on_detector_changed)
        top.controls.addWidget(self.detector_combo)

        top.controls.addWidget(QLabel("Название:"))
        self.name_edit = QLineEdit("Стандартные настройки")
        self.name_edit.setMinimumWidth(em(16))
        self.name_edit.setMaximumWidth(em(30))
        top.controls.addWidget(self.name_edit)

        save_button = button("Сохранить")
        save_button.clicked.connect(self._save_detector_settings)
        top.controls.addWidget(save_button)

        open_button = button("Открыть", "secondary")
        open_button.clicked.connect(self._open_settings_folder)
        top.controls.addWidget(open_button)
        top.controls.addStretch(1)

        top.controls.addWidget(QLabel("Текущий рецепт:"))
        self.current_recipe_edit = QLineEdit()
        self.current_recipe_edit.setReadOnly(True)
        self.current_recipe_edit.setPlaceholderText("Не выбран")
        self.current_recipe_edit.setMinimumWidth(em(14))
        self.current_recipe_edit.setMaximumWidth(em(22))
        top.controls.addWidget(self.current_recipe_edit)

        root.addWidget(top)

        # Content
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(em(0.45))
        self.image_panel = self._build_image_panel()
        self.buttons_panel = self._build_detector_buttons_panel()
        self.result_panel = self._build_result_panel()
        for panel in (self.image_panel, self.buttons_panel, self.result_panel):
            panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        content.addWidget(self.image_panel, 1)
        content.addWidget(self.buttons_panel, 2)
        content.addWidget(self.result_panel, 1)
        root.addLayout(content, 1)

        self._refresh_detector_combo()
        self._sync_current_recipe()
        self._update_result_image()

    def set_home(self, home) -> None:
        self._home = home
        if hasattr(home, "assignments"):
            try:
                home.assignments.selectionChanged.connect(self._on_home_selection_changed)
            except Exception:
                pass
        self._sync_current_recipe()
        self._update_result_image()

    def set_camera_manager(self, camera_manager) -> None:
        self._camera_manager = camera_manager
        if camera_manager is not None:
            camera_manager.frameGrabbed.connect(self._on_camera_frame)

    def _open_settings_folder(self) -> None:
        self.detectors_repo.ensure()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.detectors_repo.folder)))

    def _on_home_selection_changed(self) -> None:
        self._sync_current_recipe()
        self._update_result_image()

    def _sync_current_recipe(self) -> None:
        if not hasattr(self, "current_recipe_edit"):
            return
        recipe_name = ""
        if self._home is not None:
            try:
                recipe_name = self._home.get_selected_recipe_name(self._current_camera()) or ""
            except Exception:
                recipe_name = ""
        self.current_recipe_edit.setText(recipe_name)
        self.current_recipe_edit.setToolTip(recipe_name)

    def _current_camera(self) -> CameraType:
        value = self.camera_combo.currentData()
        return value if isinstance(value, CameraType) else DEFAULT_CAMERA

    def _on_camera_changed(self, _index: int) -> None:
        if self._suspend:
            return
        self.current_settings.camera_type = self._current_camera()
        self._refresh_detector_combo()
        self._sync_current_recipe()
        self._update_result_image()

    def _on_detector_changed(self, _index: int) -> None:
        if self._suspend:
            return
        settings = self.detector_combo.currentData()
        if isinstance(settings, DetectorSettings):
            self.current_settings = settings
            self.name_edit.setText(settings.name)
        self._update_result_image()

    def _refresh_detector_combo(self, select_name: str | None = None) -> None:
        previous = (select_name or self.detector_combo.currentText()).strip()
        settings_list = self.detectors_repo.list_for_camera(self._current_camera())
        self._suspend = True
        try:
            self.detector_combo.clear()
            selected = -1
            for index, settings in enumerate(settings_list):
                self.detector_combo.addItem(settings.name, settings)
                if settings.name == previous:
                    selected = index
            if selected < 0 and settings_list:
                selected = 0
            if selected >= 0:
                self.detector_combo.setCurrentIndex(selected)
                data = self.detector_combo.currentData()
                if isinstance(data, DetectorSettings):
                    self.current_settings = data
                    self.name_edit.setText(data.name)
            else:
                self.current_settings = DetectorSettings(
                    name=self.name_edit.text().strip() or "Стандартные настройки",
                    camera_type=self._current_camera(),
                )
        finally:
            self._suspend = False

    def mark_external_change(self, camera=None, name: str | None = None) -> None:
        """Отмечает, что файл текущего детектора изменён на главной странице."""
        if camera is not None and camera != self._current_camera():
            return
        if name is not None and name != self.current_settings.name:
            return
        self._quick_dirty = True

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._quick_dirty:
            self._quick_dirty = False
            self._refresh_detector_combo(select_name=self.current_settings.name)
            self._update_result_image()

    def _save_detector_settings(self) -> None:
        settings = self.current_settings
        settings.name = self.name_edit.text().strip()
        settings.camera_type = self._current_camera()
        if not settings.name:
            QMessageBox.warning(self, self._save_flow.kind.title, "Введите название настроек детектора.")
            return
        if self.detectors_repo.exists(settings.camera_type, settings.name):
            if not self._save_flow.confirm_overwrite(self, settings.camera_type.label):
                return
        try:
            self.detectors_repo.save(settings)
        except OSError as exc:
            logger.exception(
                "Не удалось сохранить настройки детекторов %s для камеры %s",
                settings.name,
                settings.camera_type.label,
            )
            QMessageBox.critical(self, self._save_flow.kind.title, f"Не удалось сохранить настройки:\n{exc}")
            return
        self._save_flow.notify_saved(self)
        self._refresh_detector_combo(select_name=settings.name)
        logger.info(
            "Сохранены настройки детекторов %s для камеры %s",
            settings.name,
            settings.camera_type.label,
        )
        if self._home is not None:
            self._home.refresh_assignments()


    # ------------------------------------------------------------------
    # Left panel
    # ------------------------------------------------------------------
    def _build_image_panel(self) -> SectionPanel:
        panel = SectionPanel("Изображение для настройки")
        panel.body.addWidget(caption("Исходное изображение"))
        self.source_preview = AspectImage()
        self.source_preview.setFixedHeight(em(32))
        self.source_preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._set_source_pixmap_safe()
        panel.body.addWidget(self.source_preview)

        load_row = QHBoxLayout()
        load_row.setSpacing(em(0.35))
        load_folder = button("Загрузить из папки")
        load_folder.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        load_folder.setMinimumWidth(0)
        load_folder.clicked.connect(self._load_from_folder)
        load_row.addWidget(load_folder, 1)
        self.load_camera_button = button("Загрузить с камеры")
        self.load_camera_button.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )
        self.load_camera_button.setMinimumWidth(0)
        self.load_camera_button.clicked.connect(self._load_from_camera)
        load_row.addWidget(self.load_camera_button, 1)
        panel.body.addLayout(load_row)

        test_button = button("Протестировать", "dark")
        test_button.setMinimumHeight(em(1.9))
        test_button.clicked.connect(self._update_result_image)
        panel.body.addWidget(test_button)
        panel.body.addStretch(1)
        return panel

    @staticmethod
    def _read_image(path: str | Path) -> np.ndarray | None:
        try:
            data = np.fromfile(str(path), dtype=np.uint8)
        except OSError:
            return None
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)

    def _set_source_pixmap_safe(self):
        if not hasattr(self, "source_preview"):
            return
        pm = pixmap_from_array(self.source_bgr)
        if not pm.isNull():
            self.source_preview.setSourcePixmap(pm)

    def _load_from_folder(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выбрать изображение",
            self._last_dir,
            "Изображения (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Все файлы (*)",
        )
        if not path:
            return
        image = self._read_image(path)
        if image is None:
            QMessageBox.warning(self, "Загрузка изображения", "Не удалось загрузить изображение.")
            return
        self.source_bgr = image
        self._last_dir = str(Path(path).parent)
        self._set_source_pixmap_safe()
        self._update_result_image()

    def _load_from_camera(self) -> None:
        if self._camera_manager is None:
            QMessageBox.warning(
                self,
                "Загрузка с камеры",
                "Управление камерами недоступно.",
            )
            return
        self._camera_request = self._current_camera()
        self.load_camera_button.setEnabled(False)
        self.load_camera_button.setText("Загрузка…")
        self._camera_manager.grab_frame(self._camera_request)

    def _on_camera_frame(self, camera, image, message: str) -> None:
        if self._camera_request is None or camera != self._camera_request:
            return
        self._camera_request = None
        self.load_camera_button.setEnabled(True)
        self.load_camera_button.setText("Загрузить с камеры")

        if image is None:
            QMessageBox.warning(
                self,
                "Загрузка с камеры",
                message or "Не удалось получить кадр с камеры.",
            )
            return

        self.source_bgr = image
        self._set_source_pixmap_safe()
        self._update_result_image()

    # ------------------------------------------------------------------
    # Middle panel: 5 buttons
    # ------------------------------------------------------------------
    def _build_detector_buttons_panel(self) -> SectionPanel:
        panel = SectionPanel("Тестирование детекторов")
        panel.body.setSpacing(em(0.5))

        names = [d.label for d in DefectType]
        handlers = [
            self._open_ovality,
            self._open_inclusion,
            self._open_inpaint,
            self._open_obloy,
            self._open_underfill,
        ]
        for name, handler in zip(names, handlers):
            btn = button(name)
            btn.setObjectName("DefectSelectButton")
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            btn.setMinimumHeight(em(3.2))
            btn.clicked.connect(handler)
            panel.body.addWidget(btn, 1)
        return panel

    # ------------------------------------------------------------------
    # Right panel
    # ------------------------------------------------------------------
    def _build_result_panel(self) -> SectionPanel:
        panel = SectionPanel("Результат поиска дефекта")
        panel.body.addWidget(caption("Финальный результат"))
        self.final_image = AspectImage()
        self.final_image.setFixedHeight(em(32))
        self.final_image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        panel.body.addWidget(self.final_image)

        panel.body.addSpacing(em(0.9))
        panel.body.addWidget(caption("Обнаруженные дефекты"))
        panel.body.addSpacing(em(0.9))
        self.status_table = QTableWidget(5, 2)
        self.status_table.setHorizontalHeaderLabels(["Детектор", "Статус"])
        self.status_table.verticalHeader().setVisible(False)
        self.status_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.status_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.status_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.status_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.status_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.status_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.status_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.status_table.setStyleSheet(
            "QTableWidget { font-size: 10.5pt; }"
            "QHeaderView::section { font-size: 10pt; padding: 5px 8px; }"
        )
        self._status_rows = [d.label for d in DefectType]
        for row, name in enumerate(self._status_rows):
            self.status_table.setItem(row, 0, QTableWidgetItem(name))
            item = QTableWidgetItem("NONE")
            item.setForeground(QColor(150, 150, 150))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.status_table.setItem(row, 1, item)
        panel.body.addWidget(self.status_table, 1)
        return panel

    # ------------------------------------------------------------------
    # Contour / pipelines
    # ------------------------------------------------------------------
    def _get_contour_result(self):
        if self.source_bgr is None or self._home is None:
            return None
        recipe = self._home.get_selected_recipe(self._current_camera())
        if recipe is None:
            return None
        try:
            return CapContourUtils(recipe.to_cap_params()).get_cap_contour(self.source_bgr)
        except Exception:
            return None

    def _get_contour(self):
        r = self._get_contour_result()
        return r.contour if r is not None else None

    def _contour_result_for_image(self, image):
        if image is None or self._home is None:
            return None
        recipe = self._home.get_selected_recipe(self._current_camera())
        if recipe is None:
            return None
        try:
            return CapContourUtils(recipe.to_cap_params()).get_cap_contour(image)
        except Exception:
            return None

    def _open_dialog(self, dialog_cls, settings_attr: str):
        contour_result = self._get_contour_result()
        contour = contour_result.contour if contour_result is not None else None
        settings = getattr(self.current_settings, settings_attr)
        import copy
        dlg = dialog_cls(
            settings=copy.deepcopy(settings),
            source_bgr=self.source_bgr,
            contour=contour,
            contour_result=contour_result,
            contour_provider=self._contour_result_for_image,
            camera_manager=self._camera_manager,
            camera_type=self._current_camera(),
            parent=self,
        )
        if dlg.exec():
            setattr(self.current_settings, settings_attr, dlg.accepted_settings)
            self._update_result_image()

    def _open_ovality(self):
        self._open_dialog(OvalityDialog, "ovality")

    def _open_inclusion(self):
        self._open_dialog(InclusionDialog, "inclusion")

    def _open_inpaint(self):
        self._open_dialog(InpaintDialog, "paint")

    def _open_obloy(self):
        self._open_dialog(ObloyDialog, "obloy")

    def _open_underfill(self):
        self._open_dialog(UnderfillDialog, "underfill")

    def _update_result_image(self) -> None:
        self._sync_current_recipe()
        self._set_source_pixmap_safe()
        if self.source_bgr is None:
            self.final_image.clear_image()
            self._set_all_statuses(["NONE"] * 5)
            return

        contour_result = self._get_contour_result()
        contour = contour_result.contour if contour_result is not None else None

        draw = self.source_bgr.copy()
        statuses: list[str] = []

        def run_check(fn):
            try:
                return "NG" if fn() else "OK"
            except Exception:
                return "NONE"

        if contour is not None and len(contour) >= 5:
            statuses.append(run_check(lambda: CapOvalityDefectUtils(self.current_settings.ovality).check_ovality(None, self.source_bgr, draw, None, contour)))
            def incl():
                gray = cv2.cvtColor(self.source_bgr, cv2.COLOR_BGR2GRAY)
                return CapInclusionDefectUtils(self.current_settings.inclusion).check_for_inclusions(gray, self.source_bgr, draw, None, contour)
            statuses.append(run_check(incl))
            statuses.append(run_check(lambda: CapPaintDefectUtils(self.current_settings.paint).check_for_paint_defects(None, self.source_bgr, draw, None, contour)))
            def obloy():
                blur2 = contour_result.blur2 if contour_result is not None else None
                blur1 = contour_result.blur1 if contour_result is not None else None
                cap_mask = np.zeros(self.source_bgr.shape[:2], dtype=np.uint8)
                return CapObloyDefectUtils(self.current_settings.obloy).check_for_obloy_defects(None, self.source_bgr, draw, None, contour, blur1, blur2, cap_mask)
            statuses.append(run_check(obloy))
            statuses.append(run_check(lambda: CapUnderfillDefectUtils(self.current_settings.underfill).check_for_under_fill_defects(None, self.source_bgr, draw, None, contour)))
        else:
            statuses = ["NONE"] * 5

        self._set_all_statuses(statuses)
        any_ng = any(s == "NG" for s in statuses)
        any_tested = any(s in ("OK", "NG") for s in statuses)
        verdict = "NG" if any_ng else ("OK" if any_tested else "NONE")
        color = (0, 0, 255) if verdict == "NG" else ((0, 180, 0) if verdict == "OK" else (150, 150, 150))
        self._draw_verdict(draw, verdict, color)
        self.final_image.setSourcePixmap(pixmap_from_array(draw))

    def _set_all_statuses(self, statuses: list[str]) -> None:
        if not hasattr(self, "status_table"):
            return
        colors = {"OK": QColor(0, 150, 0), "NG": QColor(220, 0, 0), "NONE": QColor(150, 150, 150)}
        for row, status in enumerate(statuses[:5]):
            item = self.status_table.item(row, 1)
            if item is None:
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.status_table.setItem(row, 1, item)
            item.setText(status)
            item.setForeground(colors.get(status, colors["NONE"]))
            font = item.font()
            font.setBold(status in ("OK", "NG"))
            item.setFont(font)

    @staticmethod
    def _draw_verdict(image: np.ndarray, text: str, bgr_color: tuple[int, int, int]) -> None:
        h, w = image.shape[:2]
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = max(1.0, w / 500.0)
        thickness = max(2, int(scale * 2))
        (tw, th), baseline = cv2.getTextSize(text, font, scale, thickness)
        pad = int(10 * scale)
        x = w - tw - pad * 2
        y = pad + th
        cv2.rectangle(image, (x - pad, pad // 2), (w - pad // 2, y + pad), (255, 255, 255), -1)
        cv2.rectangle(image, (x - pad, pad // 2), (w - pad // 2, y + pad), bgr_color, 2)
        cv2.putText(image, text, (x, y), font, scale, bgr_color, thickness, cv2.LINE_AA)

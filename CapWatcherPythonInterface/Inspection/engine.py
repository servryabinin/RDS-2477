"""Параллельная обработка кадров и сборка их по номеру изделия."""
from __future__ import annotations

import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal, QTimer

from Enums import CAMERA_TYPES, CameraType, DefectType

from .models import CameraInspectionResult, LidInspectionResult, LidStatus
from .processor import CameraProcessorRegistry

LID_ASSOCIATION_TIMEOUT_SECONDS = 10.0


class InspectionEngine(QObject):
    """Отдельно обрабатывает кадры, затем ждёт кадры всех шести камер.

    Камеры должны быть запущены до подачи крышки и выдавать ровно один
    триггерный кадр на изделие. ID — порядковый номер кадра после включения
    анализа, а не аппаратный энкодер.
    """

    cameraResultReady = Signal(object)
    lidResultReady = Signal(object)
    errorRaised = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(max_workers=len(CAMERA_TYPES), thread_name_prefix="inspect")
        self._processor = CameraProcessorRegistry()
        self._active: set[CameraType] = set()
        self._pending: dict[int, LidInspectionResult] = {}
        self._first_seen: dict[int, float] = {}
        self._finalized: set[int] = set()
        self._finalized_order: deque[int] = deque()
        self._expiry_timer = QTimer(self)
        self._expiry_timer.setInterval(250)
        self._expiry_timer.timeout.connect(self._expire_old)
        self._expiry_timer.start()

    def set_active(self, camera: CameraType, active: bool) -> None:
        if active:
            self._active.add(camera)
        else:
            self._active.discard(camera)
            self._pending.clear()
            self._first_seen.clear()

    def reset_association(self) -> None:
        """Очищает IDs между остановленной и заново запущенной линией."""
        self._pending.clear()
        self._first_seen.clear()
        self._finalized.clear()
        self._finalized_order.clear()

    def submit(
        self, camera, image, source_sequence: int, capture_monotonic_ns: int,
        recipe, detector, enabled: set[DefectType],
    ) -> None:
        if camera not in self._active:
            return
        # Номер кадра назначается до ограничения FPS предпросмотра.
        lid_id = int(source_sequence)
        self._first_seen.setdefault(lid_id, capture_monotonic_ns / 1_000_000_000)
        future = self._pool.submit(
            self._processor.process, lid_id, camera, image.copy(), recipe, detector, set(enabled)
        )
        future.add_done_callback(self._finished)

    def _finished(self, future) -> None:
        try:
            result = future.result()
        except Exception as exc:  # noqa: BLE001
            self.errorRaised.emit(f"Ошибка потока инспекции: {exc}")
            return
        self.cameraResultReady.emit(result)

    def accept_result(self, result: CameraInspectionResult) -> None:
        if self._active != set(CAMERA_TYPES):
            return
        if result.lid_id in self._finalized:
            return
        lid = self._pending.setdefault(result.lid_id, LidInspectionResult(result.lid_id))
        self._first_seen.setdefault(result.lid_id, time.monotonic())
        lid.cameras[result.camera] = result
        if result.error:
            lid.errors.append(f"{result.camera.label}: {result.error}")
        if len(lid.cameras) >= len(CAMERA_TYPES):
            self._complete(lid, incomplete=False)
        self._expire_old()

    def _expire_old(self) -> None:
        now = time.monotonic()
        for lid_id, first_seen in list(self._first_seen.items()):
            if now - first_seen >= LID_ASSOCIATION_TIMEOUT_SECONDS:
                lid = self._pending.get(lid_id)
                if lid is not None:
                    self._complete(lid, incomplete=True)

    def _complete(self, lid: LidInspectionResult, incomplete: bool) -> None:
        if lid.status is not LidStatus.PENDING:
            return
        lid.status = LidStatus.INCOMPLETE if incomplete else LidStatus.COMPLETE
        self._finalized.add(lid.lid_id)
        self._finalized_order.append(lid.lid_id)
        if len(self._finalized_order) > 4096:
            self._finalized.discard(self._finalized_order.popleft())
        lid.elapsed_ms = (time.monotonic() - self._first_seen.get(lid.lid_id, time.monotonic())) * 1000
        lid.processing_sum_ms = sum(camera.processing_ms for camera in lid.cameras.values())
        all_ok = not incomplete and len(lid.cameras) == len(CAMERA_TYPES) and all(
            not camera_result.is_ng for camera_result in lid.cameras.values()
        )
        lid.quality_code = 1 if all_ok else 2
        self.lidResultReady.emit(lid)
        self._pending.pop(lid.lid_id, None)
        self._first_seen.pop(lid.lid_id, None)

    def close(self) -> None:
        self._expiry_timer.stop()
        self._pool.shutdown(wait=False, cancel_futures=True)

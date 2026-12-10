"""Полный асинхронный цикл обработки и сборки одной крышки."""
from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QObject, QTimer, Signal

from Enums import CAMERA_TYPES, CameraType

from .association import LidAssociationService
from .camera_processor import CameraProcessorRegistry
from .config import CameraInspectionConfig
from .decision import QualityDecision
from .models import CameraInspectionResult, FramePacket


class InspectionCoordinator(QObject):
    cameraResultReady = Signal(object)
    lidResultReady = Signal(object)
    errorRaised = Signal(str)
    _frameProcessed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(
            max_workers=max(1, len(CAMERA_TYPES)), thread_name_prefix="inspect"
        )
        self._processors = CameraProcessorRegistry()
        self._association = LidAssociationService()
        self._decision = QualityDecision()
        self._active: set[CameraType] = set()
        self._frameProcessed.connect(self._on_frame_processed)
        self._expiry_timer = QTimer(self)
        self._expiry_timer.setInterval(250)
        self._expiry_timer.timeout.connect(self._expire_old)
        self._expiry_timer.start()

    def set_active(self, camera: CameraType, active: bool) -> None:
        if active:
            if camera not in self._active:
                self._association.discard_pending()
            self._active.add(camera)
        else:
            self._active.discard(camera)
            self._association.discard_pending()

    def reset_association(self) -> None:
        self._association.reset()

    def submit(
        self, packet: FramePacket, config: CameraInspectionConfig,
    ) -> None:
        if packet.camera not in self._active:
            return
        future = self._pool.submit(
            self._processors.process, packet, config,
        )
        future.add_done_callback(self._on_worker_finished)

    def submit_background(self, callback, *args) -> Future:
        """Выполняет I/O, например запись качества в модуль, вне GUI-потока."""
        return self._pool.submit(callback, *args)

    def _on_worker_finished(self, future: Future) -> None:
        try:
            result = future.result()
        except Exception as exc:  # noqa: BLE001
            self.errorRaised.emit(f"Ошибка потока инспекции: {exc}")
            return
        self._frameProcessed.emit(result)

    def _on_frame_processed(self, result: CameraInspectionResult) -> None:
        self.cameraResultReady.emit(result)
        if not self._active or result.camera not in self._active:
            return
        expected = frozenset(self._active)
        lid = self._association.add(result, expected)
        if lid is not None and expected.issubset(lid.cameras):
            complete = self._association.pop_complete(lid.lid_id)
            if complete is not None:
                complete.quality_output_enabled = expected == frozenset(CAMERA_TYPES)
                self.lidResultReady.emit(self._decision.decide(complete, incomplete=False))

    def _expire_old(self) -> None:
        if not self._active:
            return
        for lid in self._association.expire():
            lid.quality_output_enabled = self._active == set(CAMERA_TYPES)
            self.lidResultReady.emit(self._decision.decide(lid, incomplete=True))

    def close(self) -> None:
        self._expiry_timer.stop()
        self._pool.shutdown(wait=False, cancel_futures=True)

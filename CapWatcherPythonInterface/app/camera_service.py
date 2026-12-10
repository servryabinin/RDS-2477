"""Подключение камер и получение кадров через MVS SDK (Hikrobot).

Модуль не падает, если MVS SDK не установлен: в этом случае все камеры
считаются отключёнными, а приложение продолжает работать как макет.
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QObject, QThread, QTimer, Signal

from Enums import CAMERA_TYPES, CameraType, ConnectionStatus, StreamState
from Settings.local_config import LocalConfig

# ---------------------------------------------------------------------------
# Загрузка Python-обёртки MVS SDK
# ---------------------------------------------------------------------------
_MVS_CANDIDATES = (
    Path(os.environ.get("MVCAM_SDK_PATH", "")) / "MvImport",
    Path(r"C:\Program Files (x86)\MVS\Development\Samples\Python\MvImport"),
    Path(r"C:\Program Files\MVS\Development\Samples\Python\MvImport"),
)


def _find_mvs_import_dir() -> Path | None:
    for candidate in _MVS_CANDIDATES:
        if (candidate / "MvCameraControl_class.py").is_file():
            return candidate
    return None


_MVS_IMPORT_DIR = _find_mvs_import_dir()
MVS_AVAILABLE = _MVS_IMPORT_DIR is not None

if MVS_AVAILABLE and str(_MVS_IMPORT_DIR) not in sys.path:
    sys.path.insert(0, str(_MVS_IMPORT_DIR))

try:
    if not MVS_AVAILABLE:
        raise ImportError("MVS SDK не найден")
    from CameraParams_header import MV_CC_PIXEL_CONVERT_PARAM  # noqa: F401
    from MvCameraControl_class import (  # noqa: F401
        MV_CC_DEVICE_INFO,
        MV_CC_DEVICE_INFO_LIST,
        MV_FRAME_OUT,
        MV_GENTL_GIGE_DEVICE,
        MV_GIGE_DEVICE,
        MV_USB_DEVICE,
        MvCamera,
    )
    from PixelType_header import (  # noqa: F401
        PixelType_Gvsp_BGR8_Packed,
        PixelType_Gvsp_Mono8,
        PixelType_Gvsp_RGB8_Packed,
    )
except Exception:  # noqa: BLE001 — SDK может отсутствовать или не загрузиться
    MVS_AVAILABLE = False

_MV_OK = 0
_PIXEL_TYPE_MONO8 = int(globals().get("PixelType_Gvsp_Mono8", 0x01080001))
_PIXEL_TYPE_RGB8 = int(globals().get("PixelType_Gvsp_RGB8_Packed", 0x02180014))
_PIXEL_TYPE_BGR8 = int(globals().get("PixelType_Gvsp_BGR8_Packed", 0x02180015))
_STREAM_FPS_LIMIT = 25.0


def _decode_char(value: Any) -> str:
    """Декодирует строку из char-массива MVS (UTF-8, GBK или Latin-1)."""
    try:
        raw = bytes(value).split(b"\x00", 1)[0]
    except (TypeError, ValueError):
        return ""
    for encoding in ("utf-8", "gbk", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _device_serial(info: Any) -> str:
    """Серийный номер из структуры MV_CC_DEVICE_INFO."""
    layer = int(getattr(info, "nTLayerType", 0))
    try:
        if layer in (MV_GIGE_DEVICE, MV_GENTL_GIGE_DEVICE):
            return _decode_char(info.SpecialInfo.stGigEInfo.chSerialNumber)
        if layer == MV_USB_DEVICE:
            return _decode_char(info.SpecialInfo.stUsb3VInfo.chSerialNumber)
    except (AttributeError, ValueError):
        return ""
    return ""


def enumerate_devices() -> list[tuple[str, Any]]:
    """Возвращает список (серийный номер, копия структуры устройства)."""
    if not MVS_AVAILABLE:
        return []

    device_list = MV_CC_DEVICE_INFO_LIST()
    layer_types = MV_GIGE_DEVICE | MV_USB_DEVICE | MV_GENTL_GIGE_DEVICE
    ret = MvCamera.MV_CC_EnumDevices(layer_types, device_list)
    if ret != _MV_OK:
        return []

    devices: list[tuple[str, Any]] = []
    for index in range(int(device_list.nDeviceNum)):
        try:
            info = ctypes.cast(
                device_list.pDeviceInfo[index],
                ctypes.POINTER(MV_CC_DEVICE_INFO),
            ).contents
            # Копия нужна, чтобы структура жила после выхода из функции.
            info_copy = MV_CC_DEVICE_INFO.from_buffer_copy(info)
        except (ValueError, TypeError):
            continue
        devices.append((_device_serial(info_copy), info_copy))
    return devices


# ---------------------------------------------------------------------------
# Преобразование кадра MVS в numpy/OpenCV
# ---------------------------------------------------------------------------
def _frame_size(frame: Any) -> tuple[int, int, int]:
    info = frame.stFrameInfo
    width = int(info.nWidth or info.nExtendWidth)
    height = int(info.nHeight or info.nExtendHeight)
    length = int(info.nFrameLenEx or info.nFrameLen)
    return width, height, length


def _frame_to_bgr(camera: Any, frame: Any) -> np.ndarray | None:
    """Преобразует MV_FRAME_OUT в BGR-массив (OpenCV) или Grayscale."""
    width, height, length = _frame_size(frame)
    if width <= 0 or height <= 0 or length <= 0 or frame.pBufAddr is None:
        return None

    data = ctypes.string_at(frame.pBufAddr, length)
    pixel_type = int(frame.stFrameInfo.enPixelType)

    if pixel_type == _PIXEL_TYPE_MONO8:
        expected = width * height
        if len(data) < expected:
            return None
        return np.frombuffer(data, dtype=np.uint8, count=expected).reshape(
            height, width
        )

    if pixel_type == _PIXEL_TYPE_RGB8:
        expected = width * height * 3
        if len(data) < expected:
            return None
        rgb = np.frombuffer(data, dtype=np.uint8, count=expected).reshape(
            height, width, 3
        )
        # Камера отдаёт RGB, а всё приложение работает в BGR (OpenCV).
        return rgb[:, :, ::-1].copy()

    if pixel_type == _PIXEL_TYPE_BGR8:
        expected = width * height * 3
        if len(data) < expected:
            return None
        return np.frombuffer(data, dtype=np.uint8, count=expected).reshape(
            height, width, 3
        ).copy()

    # Остальные форматы (Bayer и т.п.) конвертируем силами SDK в BGR8.
    try:
        dst_size = width * height * 3
        dst_buffer = (ctypes.c_ubyte * dst_size)()
        convert_param = MV_CC_PIXEL_CONVERT_PARAM()
        convert_param.nWidth = width
        convert_param.nHeight = height
        convert_param.enSrcPixelType = frame.stFrameInfo.enPixelType
        convert_param.pSrcData = ctypes.cast(
            frame.pBufAddr, ctypes.POINTER(ctypes.c_ubyte)
        )
        convert_param.nSrcDataLen = length
        convert_param.enDstPixelType = _PIXEL_TYPE_BGR8
        convert_param.pDstBuffer = ctypes.cast(
            dst_buffer, ctypes.POINTER(ctypes.c_ubyte)
        )
        convert_param.nDstBufferSize = dst_size
        ret = camera.MV_CC_ConvertPixelType(convert_param)
        if ret != _MV_OK:
            return None
        return np.frombuffer(dst_buffer, dtype=np.uint8).reshape(
            height, width, 3
        ).copy()
    except (AttributeError, ValueError):
        return None


def _capture_single_frame(
    device_info: Any, timeout_ms: int = 3000
) -> tuple[np.ndarray | None, str]:
    """Открывает камеру, получает один кадр и закрывает её."""
    if not MVS_AVAILABLE:
        return None, "MVS SDK не установлен"

    camera = MvCamera()
    handle_created = False
    device_opened = False
    grabbing = False
    try:
        ret = camera.MV_CC_CreateHandle(device_info)
        if ret != _MV_OK:
            return None, f"Не удалось создать handle камеры (0x{ret:x})"
        handle_created = True

        ret = camera.MV_CC_OpenDevice()
        if ret != _MV_OK:
            return None, f"Не удалось открыть камеру (0x{ret:x})"
        device_opened = True

        ret = camera.MV_CC_StartGrabbing()
        if ret != _MV_OK:
            return None, f"Не удалось запустить поток (0x{ret:x})"
        grabbing = True

        frame = MV_FRAME_OUT()
        ret = camera.MV_CC_GetImageBuffer(frame, timeout_ms)
        if ret != _MV_OK:
            return None, f"Камера не отдала кадр (0x{ret:x})"
        try:
            image = _frame_to_bgr(camera, frame)
        finally:
            camera.MV_CC_FreeImageBuffer(frame)
        if image is None:
            return None, "Не удалось преобразовать кадр камеры"
        return image, ""
    except Exception as exc:  # noqa: BLE001
        return None, f"Ошибка работы с камерой: {exc}"
    finally:
        if grabbing:
            try:
                camera.MV_CC_StopGrabbing()
            except Exception:  # noqa: BLE001
                pass
        if device_opened:
            try:
                camera.MV_CC_CloseDevice()
            except Exception:  # noqa: BLE001
                pass
        if handle_created:
            try:
                camera.MV_CC_DestroyHandle()
            except Exception:  # noqa: BLE001
                pass


# ---------------------------------------------------------------------------
# Поток получения кадров одной камеры
# ---------------------------------------------------------------------------
class CameraWorker(QThread):
    """Открывает камеру и в цикле отдаёт кадры в GUI-поток."""

    frameReady = Signal(object, object)  # CameraType, np.ndarray (BGR/gray)
    frameCaptured = Signal(object, object, int, object)  # timestamp is Python int (monotonic ns)
    failed = Signal(object, str)         # CameraType, сообщение

    def __init__(self, camera: CameraType, device_info: Any, parent=None) -> None:
        super().__init__(parent)
        self.camera = camera
        self._device_info = device_info

    def run(self) -> None:  # noqa: D401 (метод Qt)
        if not MVS_AVAILABLE:
            self.failed.emit(self.camera, "MVS SDK не установлен")
            return

        camera = MvCamera()
        handle_created = False
        grabbing = False
        try:
            ret = camera.MV_CC_CreateHandle(self._device_info)
            if ret != _MV_OK:
                self.failed.emit(
                    self.camera, f"Не удалось создать handle камеры (0x{ret:x})"
                )
                return
            handle_created = True

            ret = camera.MV_CC_OpenDevice()
            if ret != _MV_OK:
                self.failed.emit(
                    self.camera, f"Не удалось открыть камеру (0x{ret:x})"
                )
                return

            ret = camera.MV_CC_StartGrabbing()
            if ret != _MV_OK:
                self.failed.emit(
                    self.camera, f"Не удалось запустить поток (0x{ret:x})"
                )
                return
            grabbing = True

            last_emit = 0.0
            frame_sequence = 0
            errors_in_row = 0
            while not self.isInterruptionRequested():
                frame = MV_FRAME_OUT()
                ret = camera.MV_CC_GetImageBuffer(frame, 500)
                if ret != _MV_OK:
                    errors_in_row += 1
                    if errors_in_row >= 12:
                        self.failed.emit(
                            self.camera,
                            f"Камера не отдаёт кадры (0x{ret:x})",
                        )
                        return
                    continue
                errors_in_row = 0
                try:
                    bgr = _frame_to_bgr(camera, frame)
                    frame_info = getattr(frame, "stFrameInfo", None)
                    device_frame_number = getattr(frame_info, "nFrameNum", None)
                finally:
                    camera.MV_CC_FreeImageBuffer(frame)
                if bgr is None:
                    continue
                now = time.monotonic()
                frame_sequence += 1
                sequence = (
                    int(device_frame_number)
                    if device_frame_number is not None
                    else frame_sequence
                )
                self.frameCaptured.emit(
                    self.camera, bgr, sequence, time.monotonic_ns()
                )
                if now - last_emit < 1.0 / _STREAM_FPS_LIMIT:
                    continue
                last_emit = now
                self.frameReady.emit(self.camera, bgr)
        except Exception as exc:  # noqa: BLE001 (поток не должен падать молча)
            self.failed.emit(self.camera, f"Ошибка работы с камерой: {exc}")
        finally:
            if grabbing:
                try:
                    camera.MV_CC_StopGrabbing()
                except Exception:  # noqa: BLE001
                    pass
            try:
                camera.MV_CC_CloseDevice()
            except Exception:  # noqa: BLE001
                pass
            if handle_created:
                try:
                    camera.MV_CC_DestroyHandle()
                except Exception:  # noqa: BLE001
                    pass


class FrameGrabWorker(QThread):
    """Одноразовый захват кадра с камеры, которая не стримит."""

    grabbed = Signal(object, object, str)  # CameraType, np.ndarray | None, сообщение

    def __init__(self, camera: CameraType, device_info: Any, parent=None) -> None:
        super().__init__(parent)
        self._camera = camera
        self._device_info = device_info

    def run(self) -> None:  # noqa: D401 (метод Qt)
        image, message = _capture_single_frame(self._device_info)
        self.grabbed.emit(self._camera, image, message)


# ---------------------------------------------------------------------------
# Менеджер камер
# ---------------------------------------------------------------------------
class CameraManager(QObject):
    """Сопоставляет камеры из local_config.json с устройствами и потоками."""

    frameReady = Signal(object, object)          # CameraType, np.ndarray (BGR/gray)
    frameCaptured = Signal(object, object, int, object)
    frameGrabbed = Signal(object, object, str)   # CameraType, np.ndarray | None, сообщение
    connectionChanged = Signal(object, object)   # CameraType, ConnectionStatus
    streamStarted = Signal(object)               # CameraType
    streamFailed = Signal(object, str)           # CameraType, сообщение
    settingsLockChanged = Signal(object, bool)   # CameraType, камера занята настройками

    def __init__(self, config: LocalConfig | None = None, parent=None) -> None:
        super().__init__(parent)
        self.config = config or LocalConfig()
        self._devices: dict[CameraType, Any] = {}
        self._all_devices: dict[str, Any] = {}
        self._connections: dict[CameraType, ConnectionStatus] = {
            camera: ConnectionStatus.DISCONNECTED for camera in CAMERA_TYPES
        }
        self._workers: dict[CameraType, CameraWorker] = {}
        self._grab_workers: dict[CameraType, FrameGrabWorker] = {}
        self._settings_workers: dict[CameraType, Any] = {}
        self._latest_frames: dict[CameraType, np.ndarray] = {}
        self._pending_grabs: set[CameraType] = set()
        self._sdk_initialized = False
        self.frameReady.connect(self._store_latest_frame)

    # ------------------------------------------------------------------
    # Подключение
    # ------------------------------------------------------------------
    def _ensure_sdk(self) -> bool:
        if not MVS_AVAILABLE:
            return False
        if not self._sdk_initialized:
            try:
                MvCamera.MV_CC_Initialize()
            except Exception:  # noqa: BLE001
                pass
            self._sdk_initialized = True
        return True

    def refresh(self) -> None:
        """Перечитывает список устройств и обновляет статусы подключения."""
        self._devices.clear()
        self._all_devices.clear()
        if self._ensure_sdk():
            for serial, device_info in enumerate_devices():
                self._all_devices[serial] = device_info
                camera = self._camera_for_serial(serial)
                if camera is not None and camera not in self._devices:
                    self._devices[camera] = device_info

        for camera in CAMERA_TYPES:
            status = (
                ConnectionStatus.CONNECTED
                if camera in self._devices
                else ConnectionStatus.DISCONNECTED
            )
            if status is not self._connections.get(camera):
                self._connections[camera] = status
                self.connectionChanged.emit(camera, status)

    def available_serials(self) -> tuple[str, ...]:
        """Серийные номера обнаруженных, ещё не назначенных камер."""
        assigned = set(self.config.camera_serials.values())
        return tuple(sorted(serial for serial in self._all_devices if serial not in assigned))

    def _camera_for_serial(self, serial: str) -> CameraType | None:
        if not serial:
            return None
        for camera in CAMERA_TYPES:
            if self.config.serial_for(camera) == serial:
                return camera
        return None

    def is_connected(self, camera: CameraType) -> bool:
        return camera in self._devices

    def connection_status(self, camera: CameraType) -> ConnectionStatus:
        return self._connections.get(
            camera, ConnectionStatus.DISCONNECTED
        )

    # ------------------------------------------------------------------
    # Захват одного кадра
    # ------------------------------------------------------------------
    def latest_frame(self, camera: CameraType) -> np.ndarray | None:
        """Последний кадр стрима (копия) или None, если кадров ещё не было."""
        frame = self._latest_frames.get(camera)
        return None if frame is None else frame.copy()

    def grab_frame(self, camera: CameraType) -> None:
        """Запрашивает один кадр; результат придёт сигналом frameGrabbed."""
        if camera in self._grab_workers or camera in self._pending_grabs:
            return

        if not self.is_connected(camera):
            self.frameGrabbed.emit(camera, None, "Камера не подключена")
            return

        if self.is_streaming(camera):
            frame = self.latest_frame(camera)
            if frame is not None:
                self.frameGrabbed.emit(camera, frame, "")
                return
            # Поток уже идёт, но первый кадр ещё не дошёл — дождёмся его.
            self._pending_grabs.add(camera)
            QTimer.singleShot(
                5000, lambda camera=camera: self._finish_pending_grab(camera)
            )
            return

        worker = FrameGrabWorker(camera, self._devices[camera], self)
        worker.grabbed.connect(self._on_frame_grabbed)
        worker.finished.connect(
            lambda camera=camera: self._on_grab_finished(camera)
        )
        self._grab_workers[camera] = worker
        worker.start()

    def _store_latest_frame(self, camera: CameraType, image: np.ndarray) -> None:
        self._latest_frames[camera] = image.copy()
        if camera in self._pending_grabs:
            self._pending_grabs.discard(camera)
            self.frameGrabbed.emit(camera, image.copy(), "")

    def _on_frame_grabbed(
        self, camera: CameraType, image: np.ndarray | None, message: str
    ) -> None:
        self.frameGrabbed.emit(camera, image, message)

    def _finish_pending_grab(self, camera: CameraType) -> None:
        if camera not in self._pending_grabs:
            return
        self._pending_grabs.discard(camera)
        self.frameGrabbed.emit(
            camera, None, "Камера не успела передать кадр"
        )

    def _on_grab_finished(self, camera: CameraType) -> None:
        worker = self._grab_workers.pop(camera, None)
        if worker is not None:
            worker.deleteLater()

    # ------------------------------------------------------------------
    # Параметры камеры (страница «Настройки камер и модуля»)
    # ------------------------------------------------------------------
    def is_settings_busy(self, camera: CameraType) -> bool:
        """Камера открыта страницей настроек и недоступна для потока."""
        return camera in self._settings_workers

    def open_camera_settings(self, camera: CameraType, *, autostart: bool = True):
        """Открывает камеру для чтения/записи параметров.

        Возвращает поток управления параметрами или ``None``, если камера
        занята потоком либо не подключена. При ``autostart=False`` вызывающий
        код должен сам подключить сигналы и запустить поток.
        """
        existing = self._settings_workers.get(camera)
        if existing is not None:
            return existing
        if self.is_streaming(camera):
            return None
        device_info = self._devices.get(camera)
        if device_info is None:
            return None

        from .camera_parameters import CameraParameterWorker

        worker = CameraParameterWorker(camera, device_info, self)
        worker.finished.connect(
            lambda camera=camera: self._on_settings_finished(camera)
        )
        self._settings_workers[camera] = worker
        self.settingsLockChanged.emit(camera, True)
        if autostart:
            worker.start()
        return worker

    def close_camera_settings(self, camera: CameraType) -> None:
        """Закрывает камеру, открытую страницей настроек."""
        worker = self._settings_workers.pop(camera, None)
        if worker is None:
            return
        worker.request_close()
        if not worker.wait(4000):
            worker.requestInterruption()
            worker.terminate()
            worker.wait(1000)
        worker.deleteLater()
        self.settingsLockChanged.emit(camera, False)

    def _on_settings_finished(self, camera: CameraType) -> None:
        worker = self._settings_workers.pop(camera, None)
        if worker is None:
            return
        worker.deleteLater()
        self.settingsLockChanged.emit(camera, False)

    # ------------------------------------------------------------------
    # Потоки
    # ------------------------------------------------------------------
    def is_streaming(self, camera: CameraType) -> bool:
        worker = self._workers.get(camera)
        return worker is not None and worker.isRunning()

    def start_stream(self, camera: CameraType) -> bool:
        """Запускает получение кадров. False — камера не подключена."""
        if self.is_settings_busy(camera):
            self.streamFailed.emit(
                camera, "Камера занята страницей настроек"
            )
            return False

        existing = self._workers.get(camera)
        if existing is not None and existing.isRunning():
            return True

        device_info = self._devices.get(camera)
        if device_info is None:
            self.streamFailed.emit(camera, "Камера не подключена")
            return False

        worker = CameraWorker(camera, device_info, self)
        worker.frameReady.connect(self.frameReady)
        worker.frameCaptured.connect(self.frameCaptured)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(
            lambda camera=camera: self._on_worker_finished(camera)
        )
        self._workers[camera] = worker
        worker.start()
        self.streamStarted.emit(camera)
        return True

    def stop_stream(self, camera: CameraType) -> None:
        worker = self._workers.pop(camera, None)
        if worker is None:
            return
        worker.requestInterruption()
        if not worker.wait(3000):
            worker.terminate()
            worker.wait(1000)
        worker.deleteLater()
        self._latest_frames.pop(camera, None)

    def stop_all(self) -> None:
        for camera in list(self._workers):
            self.stop_stream(camera)

    def shutdown(self) -> None:
        """Останавливает все потоки и освобождает MVS SDK."""
        for camera in list(self._settings_workers):
            self.close_camera_settings(camera)
        self.stop_all()
        for camera in list(self._grab_workers):
            worker = self._grab_workers.pop(camera)
            if not worker.wait(3000):
                worker.terminate()
                worker.wait(1000)
            worker.deleteLater()
        self._pending_grabs.clear()
        if MVS_AVAILABLE and self._sdk_initialized:
            try:
                MvCamera.MV_CC_Finalize()
            except Exception:  # noqa: BLE001
                pass
            self._sdk_initialized = False

    # ------------------------------------------------------------------
    # Реакция на ошибки потока
    # ------------------------------------------------------------------
    def _on_worker_failed(self, camera: CameraType, message: str) -> None:
        # Камера могла физически отключиться — обновляем статусы.
        self._latest_frames.pop(camera, None)
        self.refresh()
        self.streamFailed.emit(camera, message)

    def _on_worker_finished(self, camera: CameraType) -> None:
        worker = self._workers.get(camera)
        if worker is not None and worker.isFinished():
            self._workers.pop(camera, None)
            self._latest_frames.pop(camera, None)
            worker.deleteLater()

    # ------------------------------------------------------------------
    # Состояние для таблицы
    # ------------------------------------------------------------------
    @staticmethod
    def stream_state(is_streaming: bool, is_analysis: bool) -> StreamState:
        if is_analysis:
            return StreamState.ANALYSIS
        if is_streaming:
            return StreamState.STREAMING
        return StreamState.STOPPED

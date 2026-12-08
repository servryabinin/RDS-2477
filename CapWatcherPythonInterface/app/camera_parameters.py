"""Чтение и изменение параметров камеры через GenICam (MVS SDK).

Модуль повторяет подход проекта ``cvcore``: XML-описание возможностей камеры
загружается из устройства, а значения узлов читаются и записываются через
GenICam-порт, реализованный поверх MVS API. Если дополнительные пакеты
(``pypylon``, ``harvesters``) или MVS SDK недоступны, приложение продолжает
работать без управления параметрами.
"""
from __future__ import annotations

import ctypes
import queue
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import numpy as np
from PySide6.QtCore import QThread, Signal

from .camera_service import (
    MVS_AVAILABLE,
    MvCamera,
    _frame_size,
    _frame_to_bgr,
)

_MV_OK = 0
_MV_E_NOENOUGH_BUF = 0x8000000A

try:
    if not MVS_AVAILABLE:
        raise ImportError("MVS SDK не найден")
    import harvesters.util.pfnc as _pfnc
    from genicam.genapi import EAccessMode
    from MvCameraControl_class import MV_FRAME_OUT
    from pypylon import genicam as _basler_genicam

    GENAPI_AVAILABLE = True
except Exception:  # noqa: BLE001 — необязательные зависимости
    GENAPI_AVAILABLE = False
    MV_FRAME_OUT = None


class CameraParameterError(Exception):
    """Ошибка чтения или записи параметров камеры."""


# ---------------------------------------------------------------------------
# Модель параметра
# ---------------------------------------------------------------------------
@dataclass
class CameraParameter:
    """Один узел дерева GenICam в удобном для таблицы виде."""

    node_id: str
    name: str
    value: Any = None
    node_type: str = "Integer"
    access_mode: str = "RW"
    enum_values: list[str] | None = None
    depth: int = 0

    @property
    def editable(self) -> bool:
        return (
            self.access_mode in ("RW", "WO")
            and self.node_type not in ("Command", "Category")
        )

    @property
    def value_text(self) -> str:
        if self.value is None:
            return ""
        return str(self.value)


@dataclass(frozen=True)
class FrameMeta:
    """Метаданные кадра для подписи под изображением."""

    frame_id: int
    width: int
    height: int
    pixel_format: str

    def label(self) -> str:
        return (
            f"Кадр #{self.frame_id} | "
            f"{self.width}×{self.height} | {self.pixel_format}"
        )


# ---------------------------------------------------------------------------
# GenICam-порт поверх MVS SDK
# ---------------------------------------------------------------------------
if GENAPI_AVAILABLE:

    class _MvsGenApiPort(_basler_genicam.CPortImpl):
        """Порт GenICam, читающий и пишущий регистры камеры через MVS."""

        def __init__(self, camera: MvCamera) -> None:
            super().__init__()
            self._camera = camera

        def GetAccessMode(self):
            connected = bool(self._camera.MV_CC_IsDeviceConnected())
            return EAccessMode.RW if connected else EAccessMode.NA

        def Read(self, address, pBuffer):
            array_type = ctypes.c_ubyte * pBuffer
            array = array_type()
            ret = self._camera.MV_CC_ReadMemory(array, address, pBuffer)
            if ret != _MV_OK:
                raise CameraParameterError(
                    f"Не удалось прочитать память камеры (0x{ret:x})"
                )
            return bytes(array)

        def Write(self, address, pBuffer):
            ret = self._camera.MV_CC_WriteMemory(
                pBuffer, address, len(pBuffer)
            )
            if ret != _MV_OK:
                raise CameraParameterError(
                    f"Не удалось записать память камеры (0x{ret:x})"
                )

    _NODE_TYPE_MAPPING = {
        _basler_genicam.IInteger: "Integer",
        _basler_genicam.IFloat: "Float",
        _basler_genicam.IBoolean: "Boolean",
        _basler_genicam.IEnumeration: "Enumeration",
        _basler_genicam.IString: "String",
        _basler_genicam.ICommand: "Command",
        _basler_genicam.ICategory: "Category",
    }

    _ACCESS_MODE_MAPPING = {
        EAccessMode.NI: "NI",
        EAccessMode.NA: "NA",
        EAccessMode.RO: "RO",
        EAccessMode.WO: "WO",
        EAccessMode.RW: "RW",
    }

    def _read_camera_xml(camera: MvCamera) -> str:
        """Запрашивает у камеры GenICam XML."""
        actual_size = ctypes.c_uint(0)
        ret = camera.MV_XML_GetGenICamXML(None, 0, actual_size)
        if ret != _MV_E_NOENOUGH_BUF:
            raise CameraParameterError(
                f"Не удалось запросить размер GenICam XML (0x{ret:x})"
            )

        buffer = (ctypes.c_ubyte * actual_size.value)()
        ret = camera.MV_XML_GetGenICamXML(
            ctypes.byref(buffer), actual_size.value, actual_size
        )
        if ret != _MV_OK:
            raise CameraParameterError(
                f"Не удалось прочитать GenICam XML (0x{ret:x})"
            )
        return bytes(buffer).split(b"\x00", 1)[0].decode(
            "utf-8", errors="replace"
        )

    class MvsGenApiAdapter:
        """Обёртка над GenICam-деревом камеры."""

        def __init__(self, port: "_MvsGenApiPort", camera_xml: str) -> None:
            self._port = port
            self._node_map = _basler_genicam.CNodeMapRef()
            self._node_map._LoadXMLFromString(camera_xml)
            self._node_map._Connect(port, "Device")

        def get_feature_tree(self) -> list["_PropertyNode"]:
            nodes = self._node_map._GetNodes()
            root = next(
                (node for node in nodes if node.Node.Name == "Root"), None
            )
            if root is None:
                return []
            converted = _convert_to_property_node(root)
            return [] if converted is None else [converted]

        def get_value(self, node_id: str) -> Any:
            node = self._node_map.GetNode(node_id)
            access_mode = node.GetAccessMode()
            if access_mode not in (EAccessMode.RO, EAccessMode.RW):
                raise CameraParameterError(
                    f"Параметр «{node_id}» недоступен для чтения"
                )
            return node.GetValue()

        def set_value(self, node_id: str, value: Any) -> None:
            node = self._node_map.GetNode(node_id)
            access_mode = node.GetAccessMode()
            if access_mode not in (EAccessMode.WO, EAccessMode.RW):
                raise CameraParameterError(
                    f"Параметр «{node_id}» недоступен для записи"
                )
            node.Value = value

    @dataclass
    class _PropertyNode:
        node_id: str
        name: str
        value: Any = None
        node_type: str = "Integer"
        access_mode: str = "RW"
        children: list["_PropertyNode"] = None  # type: ignore[assignment]
        enum_values: list[str] = None  # type: ignore[assignment]

        def __post_init__(self) -> None:
            if self.children is None:
                self.children = []
            if self.enum_values is None:
                self.enum_values = []

    def _convert_to_property_node(node) -> _PropertyNode | None:
        """Преобразует узел GenICam в собственный узел дерева."""
        if type(node) not in _NODE_TYPE_MAPPING:
            return None
        try:
            if node.Node.Visibility == _basler_genicam.Invisible:
                return None
            if not node.Node.IsFeature():
                return None
        except Exception:  # noqa: BLE001 — узел может быть недоступен
            return None

        node_id = node.Node.Name
        display_name = node.Node.DisplayName

        access_mode = EAccessMode.NA
        try:
            access_mode = node.GetAccessMode()
        except Exception:  # noqa: BLE001
            pass

        node_type = _NODE_TYPE_MAPPING[type(node)]
        value: Any = None
        if access_mode in (EAccessMode.RO, EAccessMode.RW):
            try:
                value = getattr(node, "Value", None)
            except Exception:  # noqa: BLE001
                value = None

        enum_values: list[str] = []
        if isinstance(node, _basler_genicam.IEnumeration):
            try:
                enum_values = list(node.GetSymbolics())
            except Exception:  # noqa: BLE001
                enum_values = []

        children: list[_PropertyNode] = []
        try:
            raw_children = node.Node.GetChildren()
        except Exception:  # noqa: BLE001
            raw_children = []
        for child in raw_children:
            converted = _convert_to_property_node(child)
            if converted is not None:
                children.append(converted)

        return _PropertyNode(
            node_id=node_id,
            name=display_name,
            value=value,
            node_type=node_type,
            access_mode=_ACCESS_MODE_MAPPING.get(access_mode, "NA"),
            children=children,
            enum_values=enum_values,
        )


def _flatten_tree(nodes: Iterable[Any]) -> list[CameraParameter]:
    """Разворачивает дерево GenICam в плоский список строк таблицы."""
    result: list[CameraParameter] = []

    def walk(node: Any, depth: int) -> None:
        result.append(
            CameraParameter(
                node_id=node.node_id,
                name=node.name,
                value=node.value,
                node_type=node.node_type,
                access_mode=node.access_mode,
                enum_values=list(node.enum_values),
                depth=depth,
            )
        )
        for child in node.children:
            walk(child, depth + 1)

    for node in nodes:
        walk(node, 0)
    return result


def _coerce_value(parameter: CameraParameter | None, value: Any) -> Any:
    """Приводит значение из JSON или таблицы к типу узла GenICam."""
    node_type = parameter.node_type if parameter is not None else ""
    if node_type == "Integer":
        return int(value)
    if node_type == "Float":
        return float(value)
    if node_type == "Boolean":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes", "on")
    if node_type in ("Enumeration", "String"):
        return str(value)
    return value


def _frame_meta(camera: Any, frame: Any) -> FrameMeta:
    """Извлекает из MV_FRAME_OUT номер кадра, размер и формат."""
    info = frame.stFrameInfo
    width, height, _ = _frame_size(frame)
    pixel_type = int(info.enPixelType)
    if GENAPI_AVAILABLE:
        pixel_format = _pfnc.dict_by_ints.get(
            pixel_type, f"0x{pixel_type:08X}"
        )
    else:
        pixel_format = f"0x{pixel_type:08X}"
    return FrameMeta(
        frame_id=int(getattr(info, "nFrameNum", 0)),
        width=width,
        height=height,
        pixel_format=pixel_format,
    )


# ---------------------------------------------------------------------------
# Поток управления параметрами камеры и предпросмотром
# ---------------------------------------------------------------------------
class CameraParameterWorker(QThread):
    """Открывает камеру, отдаёт параметры и кадры предпросмотра."""

    parametersLoaded = Signal(object, object)     # CameraType, list[CameraParameter]
    parametersApplied = Signal(object, object, str)  # CameraType, rows, сообщение
    previewChanged = Signal(object, bool)         # CameraType, включён
    frameReady = Signal(object, object, object)   # CameraType, np.ndarray, FrameMeta
    failed = Signal(object, str)                  # CameraType, сообщение
    closed = Signal(object)                       # CameraType

    def __init__(self, camera, device_info: Any, parent=None) -> None:
        super().__init__(parent)
        self.camera = camera
        self._device_info = device_info
        self._commands: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._parameters: dict[str, CameraParameter] = {}
        self._preview = False

    # ------------------------------------------------------------------
    # Команды из GUI-потока
    # ------------------------------------------------------------------
    def request_apply(self, values: Mapping[str, Any]) -> None:
        self._commands.put(("apply", dict(values)))

    def request_preview(self, enabled: bool) -> None:
        self._commands.put(("preview", bool(enabled)))

    def request_refresh(self) -> None:
        self._commands.put(("refresh", None))

    def request_close(self) -> None:
        self._commands.put(("close", None))

    # ------------------------------------------------------------------
    # Работа в отдельном потоке
    # ------------------------------------------------------------------
    def run(self) -> None:  # noqa: D401 (метод Qt)
        if not MVS_AVAILABLE:
            self.failed.emit(self.camera, "MVS SDK не установлен")
            self.closed.emit(self.camera)
            return
        if not GENAPI_AVAILABLE:
            self.failed.emit(
                self.camera,
                "Для работы с параметрами установите pypylon и harvesters",
            )
            self.closed.emit(self.camera)
            return

        camera = MvCamera()
        handle_created = False
        device_opened = False
        grabbing = False
        try:
            ret = camera.MV_CC_CreateHandle(self._device_info)
            if ret != _MV_OK:
                self.failed.emit(
                    self.camera,
                    f"Не удалось создать handle камеры (0x{ret:x})",
                )
                return
            handle_created = True

            ret = camera.MV_CC_OpenDevice()
            if ret != _MV_OK:
                self.failed.emit(
                    self.camera,
                    f"Не удалось открыть камеру (0x{ret:x})",
                )
                return
            device_opened = True

            port = _MvsGenApiPort(camera)
            adapter = MvsGenApiAdapter(port, _read_camera_xml(camera))
            rows = self._load_parameters(adapter)
            self.parametersLoaded.emit(self.camera, rows)

            while not self.isInterruptionRequested():
                command = self._next_command()
                if command is not None:
                    kind, payload = command
                    if kind == "close":
                        break
                    if kind == "preview":
                        if payload and not grabbing:
                            ret = camera.MV_CC_StartGrabbing()
                            if ret == _MV_OK:
                                grabbing = True
                                self._preview = True
                                self.previewChanged.emit(self.camera, True)
                            else:
                                self.failed.emit(
                                    self.camera,
                                    "Не удалось запустить поток "
                                    f"(0x{ret:x})",
                                )
                        elif not payload and grabbing:
                            camera.MV_CC_StopGrabbing()
                            grabbing = False
                            self._preview = False
                            self.previewChanged.emit(self.camera, False)
                    elif kind == "apply":
                        message = self._apply_values(adapter, payload)
                        rows = self._load_parameters(adapter)
                        self.parametersApplied.emit(
                            self.camera, rows, message
                        )
                    elif kind == "refresh":
                        rows = self._load_parameters(adapter)
                        self.parametersLoaded.emit(self.camera, rows)

                if grabbing:
                    self._grab_preview(camera)
                else:
                    self.msleep(15)
        except Exception as exc:  # noqa: BLE001 — поток не должен падать
            self.failed.emit(self.camera, f"Ошибка параметров камеры: {exc}")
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
            self.closed.emit(self.camera)

    def _next_command(self) -> tuple[str, Any] | None:
        try:
            return self._commands.get_nowait()
        except queue.Empty:
            return None

    def _load_parameters(self, adapter: "MvsGenApiAdapter") -> list[CameraParameter]:
        rows = _flatten_tree(adapter.get_feature_tree())
        self._parameters = {row.node_id: row for row in rows}
        return rows

    def _grab_preview(self, camera: MvCamera) -> None:
        frame = MV_FRAME_OUT()
        ret = camera.MV_CC_GetImageBuffer(frame, 40)
        if ret != _MV_OK:
            return
        try:
            image = _frame_to_bgr(camera, frame)
            meta = _frame_meta(camera, frame)
        finally:
            camera.MV_CC_FreeImageBuffer(frame)
        if image is not None:
            self.frameReady.emit(self.camera, image, meta)

    def _apply_values(
        self,
        adapter: "MvsGenApiAdapter",
        values: Mapping[str, Any],
    ) -> str:
        errors: list[str] = []
        for node_id, raw_value in values.items():
            parameter = self._parameters.get(node_id)
            if parameter is None or not parameter.editable:
                continue
            try:
                value = _coerce_value(parameter, raw_value)
                adapter.set_value(node_id, value)
            except Exception as exc:  # noqa: BLE001
                name = parameter.name or node_id
                errors.append(f"{name}: {exc}")
        if errors:
            return "Не удалось применить некоторые параметры:\n" + "\n".join(
                errors[:5]
            )
        return ""

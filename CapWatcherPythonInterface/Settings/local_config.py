"""Постоянные назначения камер и выбранных для них настроек."""
from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from pathlib import Path

from Enums import CAMERA_TYPES, CameraKind, CameraType
from Enums.camera_type import build_camera_catalog

from .folders import PROJECT_ROOT

CAMERA_CONFIG_FILE = PROJECT_ROOT / "local_config.json"
LEGACY_KINDS = {
    "BottomCamera1": CameraKind.TOP,
    "BottomCamera2": CameraKind.TOP,
    "FrontCamera1": CameraKind.SIDE,
    "FrontCamera2": CameraKind.SIDE,
    "FrontCamera3": CameraKind.SIDE,
    "FrontCamera4": CameraKind.SIDE,
}
LEGACY_LABELS = {
    "BottomCamera1": "Верхняя камера 1",
    "BottomCamera2": "Верхняя камера 2",
    "FrontCamera1": "Боковая камера 1",
    "FrontCamera2": "Боковая камера 2",
    "FrontCamera3": "Боковая камера 3",
    "FrontCamera4": "Боковая камера 4",
}


class LocalConfig:
    """Загружает текущий формат и без потери профилей мигрирует старый."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else CAMERA_CONFIG_FILE
        self._records: list[dict] = []
        self._serials: dict[CameraType, str] = {}
        self._selections: dict[CameraType, dict[str, str]] = {}
        self._active_module: dict[str, str] = {}
        self.load()

    def load(self) -> dict[CameraType, str]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        module = data.get("module", {})
        self._active_module = {
            "type": str(module.get("type", "")),
            "profile": str(module.get("profile", "")),
        } if isinstance(module, dict) else {}

        source = data.get("cameras")
        records: list[dict] = []
        if isinstance(source, list):
            for entry in source:
                if not isinstance(entry, dict) or not entry.get("id"):
                    continue
                selected = entry.get("selected", {})
                records.append({
                    "id": str(entry["id"]),
                    "serial": str(entry.get("serial", "")).strip(),
                    "kind": CameraKind.from_value(entry.get("kind", "top")).value,
                    "label": str(entry.get("label", "")),
                    "selected": dict(selected) if isinstance(selected, dict) else {},
                })
        else:
            # Миграция старого формата с ключами BottomCamera1/FrontCamera1.
            legacy_data = source if isinstance(source, dict) else data
            for code, entry in legacy_data.items():
                if code == "module" or not isinstance(entry, (dict, str, int)):
                    continue
                if code not in LEGACY_KINDS:
                    continue
                value = entry if isinstance(entry, dict) else {"serial": entry}
                serial = str(value.get("serial", "")).strip()
                selected = value.get("selected", {})
                if serial or selected:
                    records.append({
                        "id": code,
                        "serial": serial,
                        "kind": LEGACY_KINDS[code].value,
                        "label": LEGACY_LABELS[code],
                        "selected": dict(selected) if isinstance(selected, dict) else {},
                    })

        catalog = build_camera_catalog(records)
        for record, camera in zip(records, catalog):
            record["label"] = camera.label
        CAMERA_TYPES[:] = catalog
        self._records = records
        self._serials = {
            camera: record["serial"]
            for camera, record in zip(catalog, records)
        }
        self._selections = {
            camera: dict(record["selected"])
            for camera, record in zip(catalog, records)
        }
        return dict(self._serials)

    @property
    def camera_serials(self) -> Mapping[CameraType, str]:
        return dict(self._serials)

    def serial_for(self, camera: CameraType) -> str:
        return self._serials.get(camera, "")

    def selection_for(self, camera: CameraType, kind: str) -> str | None:
        return self._selections.get(camera, {}).get(kind) or None

    def set_selection(self, camera: CameraType, kind: str, name: str | None) -> None:
        self.set_selections(camera, {kind: name})

    def set_selections(self, camera: CameraType, selections: Mapping[str, str | None]) -> None:
        current = self._selections.setdefault(camera, {})
        for kind, name in selections.items():
            if name:
                current[kind] = name
            else:
                current.pop(kind, None)
        self._sync_records()
        self.save()

    @property
    def active_module_selection(self) -> Mapping[str, str]:
        return dict(self._active_module)

    def set_active_module(self, module_type: str, profile: str) -> None:
        self._active_module = {"type": module_type, "profile": profile}
        self.save()

    def configured_cameras(self) -> tuple[CameraType, ...]:
        return tuple(CAMERA_TYPES)

    @property
    def camera_assignments(self) -> tuple[tuple[CameraType, str], ...]:
        catalog = build_camera_catalog(self._records)
        return tuple(
            (camera, record["serial"])
            for camera, record in zip(catalog, self._records)
        )

    def add_camera(self, serial: str, kind: CameraKind | str) -> CameraType:
        serial = str(serial).strip()
        if not serial:
            raise ValueError("Укажите серийный номер камеры")
        if any(record["serial"] == serial for record in self._records):
            raise ValueError("Эта камера уже назначена")
        camera_kind = CameraKind.from_value(kind)
        camera_id = f"Camera_{uuid.uuid4().hex[:12]}"
        next_number = max(
            (self._label_number(record.get("label", "")) for record in self._records if record.get("kind") == camera_kind.value),
            default=0,
        ) + 1
        prefix = "Верхняя" if camera_kind is CameraKind.TOP else "Боковая"
        label = f"{prefix} камера {next_number}"
        self._records.append({
            "id": camera_id,
            "serial": serial,
            "kind": camera_kind.value,
            "label": label,
            "selected": {},
        })
        self._refresh_lookup()
        self.save()
        return next(
            camera
            for camera, _serial in self.camera_assignments
            if camera.code == camera_id
        )

    def remove_camera(self, camera: CameraType) -> None:
        self._records = [record for record in self._records if record["id"] != camera.code]
        self._selections.pop(camera, None)
        self._serials.pop(camera, None)
        self._refresh_lookup()
        self.save()

    def change_camera_kind(self, camera: CameraType, kind: CameraKind | str) -> None:
        new_kind = CameraKind.from_value(kind)
        for record in self._records:
            if record["id"] == camera.code:
                record["kind"] = new_kind.value
                next_number = max(
                    (self._label_number(entry.get("label", "")) for entry in self._records if entry is not record and entry.get("kind") == new_kind.value),
                    default=0,
                ) + 1
                prefix = "Верхняя" if new_kind is CameraKind.TOP else "Боковая"
                record["label"] = f"{prefix} камера {next_number}"
                break
        self._refresh_lookup()
        self.save()

    def _reload_catalog(self) -> None:
        CAMERA_TYPES[:] = build_camera_catalog(self._records)
        self._refresh_lookup()

    def _refresh_lookup(self) -> None:
        record_cameras = build_camera_catalog(self._records)
        self._serials = {
            camera: record["serial"]
            for camera, record in zip(record_cameras, self._records)
        }
        self._selections = {
            camera: dict(record["selected"])
            for camera, record in zip(record_cameras, self._records)
        }

    @staticmethod
    def _label_number(label: str) -> int:
        try:
            return int(str(label).rsplit(" ", 1)[-1])
        except ValueError:
            return 0

    def _sync_records(self) -> None:
        for camera in CAMERA_TYPES:
            record = next(
                (
                    entry
                    for entry in self._records
                    if entry["id"] == camera.code
                ),
                None,
            )
            if record is not None:
                record["selected"] = dict(self._selections.get(camera, {}))

    def save(self) -> None:
        self._sync_records()
        payload = {
            "module": dict(self._active_module),
            "cameras": [
                dict(record, selected=dict(record.get("selected", {})))
                for record in self._records
            ],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

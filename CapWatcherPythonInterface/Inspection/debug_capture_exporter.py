"""Временная выгрузка исходных кадров, сгруппированных по ID крышки."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from threading import RLock

import cv2

from Enums import CAMERA_TYPES
from Settings.folders import PROJECT_ROOT

from .models import CameraInspectionResult, LidInspectionResult


class LidDebugCaptureExporter:
    """Сохраняет кадры и манифест проверки склейки по ID крышки."""

    def __init__(self, base_directory: str | Path | None = None) -> None:
        self.base_directory = Path(base_directory or PROJECT_ROOT / "DebugCovers")
        self._session_directory: Path | None = None
        self._records: dict[int, dict] = {}
        self._occurrences: dict[int, int] = {}
        self._lock = RLock()

    @property
    def session_directory(self) -> Path | None:
        return self._session_directory

    def save_frame(self, result: CameraInspectionResult) -> Path:
        """Записывает именно исходный кадр, без контуров и разметки."""
        with self._lock:
            self._ensure_session()
            record = self._records.get(result.lid_id)
            if (
                record is None
                or record["status"] != "Сбор кадров"
                or result.camera.code in record["frames"]
            ):
                record = self._new_record(result.lid_id)
            safe_code = re.sub(r"[^A-Za-z0-9_-]", "_", result.camera.code)
            filename = f"{safe_code}.jpg"
            image_path = record["directory"] / filename
            encoded_ok, encoded = cv2.imencode(".jpg", result.image)
            if not encoded_ok:
                raise OSError(f"Не удалось закодировать кадр {result.camera.label}")
            image_path.write_bytes(encoded.tobytes())
            record["frames"][result.camera.code] = {
                "camera": result.camera.label,
                "file": filename,
                "frame_id": result.lid_id,
                "captured_monotonic_ns": result.captured_monotonic_ns,
                "received_at": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                "processing_ms": round(result.processing_ms, 3),
                "is_ng": result.is_ng,
            }
            self._write_manifest(record)
            return image_path

    def finalize(self, result: LidInspectionResult) -> Path | None:
        """Записывает фактически пришедшие и недостающие камеры."""
        with self._lock:
            record = self._records.get(result.lid_id)
            if record is None:
                return None
            expected = [camera for camera in CAMERA_TYPES if camera in result.expected_cameras]
            received = [camera for camera in CAMERA_TYPES if camera.code in record["frames"]]
            missing = [camera for camera in expected if camera not in result.cameras]
            record.update({
                "status": result.status.value,
                "expected_cameras": [camera.code for camera in expected],
                "received_cameras": [camera.code for camera in received],
                "missing_cameras": [camera.code for camera in missing],
                "quality_code": result.quality_code,
                "elapsed_ms": round(result.elapsed_ms, 3),
                "processing_sum_ms": round(result.processing_sum_ms, 3),
            })
            path = self._write_manifest(record)
            return path

    def _ensure_session(self) -> None:
        if self._session_directory is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self._session_directory = self.base_directory / stamp
        self._session_directory.mkdir(parents=True, exist_ok=True)

    def _new_record(self, lid_id: int) -> dict:
        self._occurrences[lid_id] = self._occurrences.get(lid_id, 0) + 1
        occurrence = self._occurrences[lid_id]
        suffix = f"_repeat{occurrence:02d}" if occurrence > 1 else ""
        folder = f"Cover_{lid_id:08d}{suffix}"
        directory = self._session_directory / folder
        directory.mkdir(parents=True, exist_ok=True)
        record = {
            "lid_id": lid_id,
            "status": "Сбор кадров",
            "expected_cameras": [],
            "received_cameras": [],
            "missing_cameras": [],
            "quality_code": None,
            "frames": {},
            "directory": directory,
        }
        self._records[lid_id] = record
        return record

    @staticmethod
    def _write_manifest(record: dict) -> Path:
        directory: Path = record["directory"]
        manifest_path = directory / "manifest.json"
        payload = {key: value for key, value in record.items() if key != "directory"}
        temporary_path = manifest_path.with_suffix(".json.tmp")
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(manifest_path)
        return manifest_path

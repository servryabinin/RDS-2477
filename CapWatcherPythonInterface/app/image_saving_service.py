"""Сохранение кадров инспекции по времени, камерам и результату проверки."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from threading import RLock
from typing import Any

import cv2
import numpy as np

from Enums import CAMERA_TYPES, CameraType
from Settings.folders import PROJECT_ROOT, SETTINGS_ROOT


CATEGORIES = ("Duplicate", "NG", "OK")
DEFAULT_BASE_DIRECTORY = PROJECT_ROOT / "SavedImages"
SETTINGS_FILE = SETTINGS_ROOT / "image_saving.json"


class ImageSavingService:
    """Создаёт временные наборы папок и записывает классифицированные кадры.

    Кадр сохраняется в `General/<category>` и `<camera.code>/<category>`.
    Для Duplicate нет отдельных флажков: дубликаты всегда сохраняются.
    """

    def __init__(self, settings_file: str | Path | None = None) -> None:
        self.settings_file = Path(settings_file or SETTINGS_FILE)
        self._lock = RLock()
        self.base_directory = DEFAULT_BASE_DIRECTORY
        self.rotation_hours = 6
        self.camera_rules = self._default_rules()
        self.general_rules = {"OK": False, "NG": True}
        self._session_directory: Path | None = None
        self._session_started: datetime | None = None
        self._next_rotation: datetime | None = None
        self._sequence = 0
        self.load()

    @staticmethod
    def _default_rules() -> dict[str, dict[str, bool]]:
        return {
            camera.code: {"OK": False, "NG": True}
            for camera in CAMERA_TYPES
        }

    def load(self) -> None:
        try:
            data = json.loads(self.settings_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        base = data.get("BaseDirectory")
        if isinstance(base, str) and base.strip():
            self.base_directory = Path(base).expanduser()
        try:
            self.rotation_hours = max(1, min(720, int(data.get("RotationHours", 6))))
        except (TypeError, ValueError):
            self.rotation_hours = 6
        raw_rules = data.get("Cameras", {})
        if isinstance(raw_rules, dict):
            rules = self._default_rules()
            for camera in CAMERA_TYPES:
                raw = raw_rules.get(camera.code)
                if isinstance(raw, dict):
                    rules[camera.code] = {
                        "OK": bool(raw.get("OK", rules[camera.code]["OK"])),
                        "NG": bool(raw.get("NG", rules[camera.code]["NG"])),
                    }
            self.camera_rules = rules
        raw_general = data.get("General", {})
        if isinstance(raw_general, dict):
            self.general_rules = {
                "OK": bool(raw_general.get("OK", False)),
                "NG": bool(raw_general.get("NG", True)),
            }

    def configure(
        self,
        *,
        base_directory: str | Path,
        rotation_hours: int,
        camera_rules: dict[str, dict[str, bool]],
        general_rules: dict[str, bool],
    ) -> None:
        root = Path(base_directory).expanduser()
        if not root.is_absolute():
            raise ValueError("Укажите абсолютный путь к папке сохранения")
        hours = int(rotation_hours)
        if not 1 <= hours <= 720:
            raise ValueError("Цикл сохранения должен быть от 1 до 720 часов")
        rules = self._default_rules()
        for camera in CAMERA_TYPES:
            values = camera_rules.get(camera.code, {})
            rules[camera.code] = {
                "OK": bool(values.get("OK", False)),
                "NG": bool(values.get("NG", False)),
            }
        with self._lock:
            rotate = root != self.base_directory or hours != self.rotation_hours
            self.base_directory = root
            self.rotation_hours = hours
            self.camera_rules = rules
            self.general_rules = {
                "OK": bool(general_rules.get("OK", False)),
                "NG": bool(general_rules.get("NG", False)),
            }
            if rotate:
                self._session_directory = None
                self._session_started = None
                self._next_rotation = None
            self.settings_file.parent.mkdir(parents=True, exist_ok=True)
            self.settings_file.write_text(
                json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "BaseDirectory": str(self.base_directory),
            "RotationHours": self.rotation_hours,
            "Cameras": self.camera_rules,
            "General": self.general_rules,
        }

    def ensure_base_directory(self) -> Path:
        self.base_directory.mkdir(parents=True, exist_ok=True)
        return self.base_directory

    @property
    def current_directory(self) -> Path:
        return self.base_directory

    def save_inspection_image(
        self,
        camera: CameraType,
        image: np.ndarray,
        category: str,
        *,
        defects: tuple[str, ...] | list[str] = (),
        captured_at: datetime | None = None,
    ) -> list[Path]:
        """Сохраняет кадр по результату OK, NG или Duplicate.

        Возвращает записанные пути. Для неотмеченных OK/NG вернёт пустой список.
        """
        if camera not in CAMERA_TYPES:
            raise ValueError(f"Неизвестная камера: {camera}")
        category = str(getattr(category, "value", category))
        if category not in CATEGORIES:
            raise ValueError(f"Неизвестная категория изображения: {category}")
        if not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("Нельзя сохранить пустой кадр")
        with self._lock:
            save_general = category == "Duplicate" or self.general_rules[category]
            save_camera = (
                category == "Duplicate" or self.camera_rules[camera.code][category]
            )
            if not save_general and not save_camera:
                return []
            now = captured_at or datetime.now()
            session = self._ensure_session(now)
            self._sequence += 1
            filename = (
                f"{now:%Y%m%d_%H%M%S_%f}_{camera.code}_"
                f"{self._sequence:06d}_{category}"
            )
            defect_names = []
            for defect in defects:
                label = str(getattr(defect, "label", getattr(defect, "value", defect)))
                safe_label = re.sub(r'[<>:"/\\|?*]', "_", label).strip()
                if safe_label and safe_label not in defect_names:
                    defect_names.append(safe_label)
            if defect_names:
                filename += "_" + ",".join(defect_names)
            filename += ".jpg"
            destinations = []
            if save_general:
                destinations.append(session / "General" / category / filename)
            if save_camera:
                destinations.append(session / camera.code / category / filename)
            saved: list[Path] = []
            for path in destinations:
                path.parent.mkdir(parents=True, exist_ok=True)
                encoded_ok, encoded = cv2.imencode(".jpg", image)
                if not encoded_ok:
                    raise OSError(f"Не удалось закодировать изображение: {path}")
                try:
                    path.write_bytes(encoded.tobytes())
                except OSError as exc:
                    raise OSError(
                        f"Не удалось записать изображение: {path}: {exc}"
                    ) from exc
                saved.append(path)
            return saved

    def _ensure_session(self, now: datetime) -> Path:
        if (
            self._session_directory is None
            or not self._session_directory.is_dir()
            or self._next_rotation is None
            or now >= self._next_rotation
        ):
            self._create_session(now)
        assert self._session_directory is not None
        return self._session_directory

    def _create_session(self, now: datetime) -> None:
        base = self.ensure_base_directory()
        name = now.strftime("%d-%m-%Y %H-%M")
        candidate = base / name
        suffix = 2
        while candidate.exists():
            candidate = base / f"{name} ({suffix})"
            suffix += 1
        candidate.mkdir(parents=True)
        for folder in ("General", *(camera.code for camera in CAMERA_TYPES)):
            for category in CATEGORIES:
                (candidate / folder / category).mkdir(parents=True, exist_ok=True)
        self._session_directory = candidate
        self._session_started = now
        self._next_rotation = now + timedelta(hours=self.rotation_hours)


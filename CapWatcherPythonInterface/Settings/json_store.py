"""Переиспользуемое JSON-хранилище настроек."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_INVALID_FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1F]')


def sanitize_file_stem(value: str) -> str:
    """Убирает из имени файла символы, недопустимые в Windows."""
    result = _INVALID_FILE_CHARS.sub("_", value).strip(" .")
    return result or "settings"


class JsonSettingsStore:
    """Хранит набор JSON-файлов в одной папке.

    Класс не зависит от Qt и конкретного типа настроек, поэтому его можно
    переиспользовать для рецептов, детекторов, камер и модуля.
    """

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)

    def ensure(self) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder

    def path_for(self, file_stem: str) -> Path:
        return self.folder / f"{file_stem}.json"

    def save(self, file_stem: str, data: Mapping[str, Any]) -> Path:
        self.ensure()
        path = self.path_for(file_stem)
        temp_path = path.with_name(f"{path.name}.tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        temp_path.write_text(payload, encoding="utf-8")
        temp_path.replace(path)
        return path

    def load(self, file_stem: str) -> dict[str, Any]:
        path = self.path_for(file_stem)
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError(f"Ожидался JSON-объект в файле {path.name}")  # noqa: TRY004
        return data

    def exists(self, file_stem: str) -> bool:
        return self.path_for(file_stem).is_file()

    def list_stems(self, prefix: str | None = None) -> list[str]:
        if not self.folder.exists():
            return []
        stems = [
            path.stem
            for path in self.folder.glob("*.json")
            if prefix is None or path.stem.startswith(prefix)
        ]
        return sorted(stems, key=str.casefold)

"""Связь результатов кадров с ID крышки и обработка пропусков."""
from __future__ import annotations

import time
from collections import deque

from Enums import CameraType

from .models import CameraInspectionResult, LidInspectionResult

LID_ASSOCIATION_TIMEOUT_SECONDS = 10.0
FINALIZED_ID_CACHE_SIZE = 4096


class LidAssociationService:
    """Собирает кадры по общему порядковому ID камеры."""

    def __init__(self, timeout_seconds: float = LID_ASSOCIATION_TIMEOUT_SECONDS) -> None:
        self.timeout_seconds = timeout_seconds
        self._pending: dict[int, LidInspectionResult] = {}
        self._first_seen: dict[int, float] = {}
        self._finalized: set[int] = set()
        self._finalized_order: deque[int] = deque()

    def add(
        self, result: CameraInspectionResult,
        expected_cameras: frozenset[CameraType],
    ) -> LidInspectionResult | None:
        if result.lid_id in self._finalized:
            return None
        lid = self._pending.setdefault(result.lid_id, LidInspectionResult(result.lid_id))
        lid.expected_cameras = expected_cameras
        captured_at = result.captured_monotonic_ns / 1_000_000_000
        self._first_seen.setdefault(result.lid_id, captured_at or time.monotonic())
        lid.cameras[result.camera] = result
        if result.error:
            lid.errors.append(f"{result.camera.label}: {result.error}")
        return lid

    def pop_complete(self, lid_id: int) -> LidInspectionResult | None:
        lid = self._pending.get(lid_id)
        return None if lid is None else self._finalize(lid)

    def expire(self, now: float | None = None) -> list[LidInspectionResult]:
        now = time.monotonic() if now is None else now
        expired = []
        for lid_id, first_seen in list(self._first_seen.items()):
            if now - first_seen < self.timeout_seconds:
                continue
            lid = self._pending.get(lid_id)
            if lid is not None:
                expired.append(self._finalize(lid))
        return expired

    def discard_pending(self) -> None:
        self._pending.clear()
        self._first_seen.clear()

    def reset(self) -> None:
        self.discard_pending()
        self._finalized.clear()
        self._finalized_order.clear()

    def _finalize(self, lid: LidInspectionResult) -> LidInspectionResult:
        self._pending.pop(lid.lid_id, None)
        first_seen = self._first_seen.pop(lid.lid_id, time.monotonic())
        lid.elapsed_ms = max(0.0, time.monotonic() - first_seen) * 1000
        self._finalized.add(lid.lid_id)
        self._finalized_order.append(lid.lid_id)
        if len(self._finalized_order) > FINALIZED_ID_CACHE_SIZE:
            self._finalized.discard(self._finalized_order.popleft())
        return lid

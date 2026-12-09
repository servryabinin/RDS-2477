"""Единый интерфейс адаптера дефектного алгоритма."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from ImageProcessing.ContourProcessor import CapContourResult
from Settings.detector import DetectorSettings


class DefectDetector(ABC):
    @abstractmethod
    def check(
        self, image: np.ndarray, gray: np.ndarray, draw: np.ndarray,
        contour_result: CapContourResult, settings: DetectorSettings,
    ) -> bool:
        """Возвращает True, если найден дефект; ошибки должны пробрасываться."""
        raise NotImplementedError

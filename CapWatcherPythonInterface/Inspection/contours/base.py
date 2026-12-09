"""Интерфейс поиска контура для стратегии камеры."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from ImageProcessing.ContourProcessor import CapContourResult
from Settings.recipe import RecipeSettings


class ContourProcessor(ABC):
    @abstractmethod
    def find(self, image: np.ndarray, recipe: RecipeSettings) -> CapContourResult | None:
        raise NotImplementedError

"""Адаптер над текущим поиском контура для верхней камеры."""
from __future__ import annotations

import numpy as np

from ImageProcessing.ContourProcessor import CapContourUtils, CapContourResult
from Settings.recipe import RecipeSettings

from .base import ContourProcessor


class TopContourProcessor(ContourProcessor):
    def find(self, image: np.ndarray, recipe: RecipeSettings) -> CapContourResult | None:
        return CapContourUtils(recipe.to_cap_params()).get_cap_contour(image)

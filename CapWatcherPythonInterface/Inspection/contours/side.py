"""Временная стратегия боковых камер.

Пока специализированного бокового алгоритма в проекте нет, применяется
реализация верхней камеры. Этот класс — точка замены при появлении алгоритма.
"""
from .top import TopContourProcessor


class SideContourProcessor(TopContourProcessor):
    pass

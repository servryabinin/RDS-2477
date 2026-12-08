"""Реализация конфигурации Овен ПР-205."""
from Settings.module import ModuleSettings

from ..base import AbstractModule
from ..module_type import ModuleType
from ...Protocols.protocol_type import ProtocolType


class OvenPR205Module(AbstractModule):
    module_type = ModuleType.OVEN_PR_205.value

    def __init__(self, protocol_type: ProtocolType) -> None:
        super().__init__(protocol_type)

    def apply_settings(self, settings: ModuleSettings) -> None:
        if settings.module_type != self.module_type:
            raise ValueError("Профиль не соответствует типу Овен ПР-205")
        self.settings = settings

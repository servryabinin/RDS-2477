"""Реализация конфигурации PROMPOWER PMP301-24A8."""
from Settings.module import ModuleSettings

from ..base import AbstractModule
from ..module_type import ModuleType
from ...Protocols.protocol_type import ProtocolType


class PrompowerPMP30124A8Module(AbstractModule):
    module_type = ModuleType.PROMPOWER_PMP301_24A8.value

    def __init__(self, protocol_type: ProtocolType) -> None:
        super().__init__(protocol_type)

    def apply_settings(self, settings: ModuleSettings) -> None:
        if settings.module_type != self.module_type:
            raise ValueError("Профиль не соответствует типу PROMPOWER PMP301-24A8")
        self.settings = settings

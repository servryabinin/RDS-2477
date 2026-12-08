"""Фабрика поддерживаемых модулей."""
from .module_type import ModuleType
from .oven_pr205.module import OvenPR205Module
from .prompower_pmp301_24a8.module import PrompowerPMP30124A8Module
from ..Protocols.protocol_type import ProtocolType


def create_module(module_type: ModuleType | str, protocol_type: ProtocolType | str):
    module_type = (
        module_type
        if isinstance(module_type, ModuleType)
        else ModuleType.from_value(module_type)
    )
    protocol_type = (
        protocol_type
        if isinstance(protocol_type, ProtocolType)
        else ProtocolType.from_value(protocol_type)
    )
    if module_type is ModuleType.OVEN_PR_205:
        return OvenPR205Module(protocol_type)
    if module_type is ModuleType.PROMPOWER_PMP301_24A8:
        return PrompowerPMP30124A8Module(protocol_type)
    raise ValueError(f"Модуль {module_type} не поддерживается")

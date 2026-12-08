"""Подключение и управление внешними модулями CapWatcher."""
from .Modules import AbstractModule, ModuleType, create_module
from .Protocols import AbstractProtocol, ProtocolType, create_protocol

__all__ = [
    "AbstractModule",
    "AbstractProtocol",
    "ModuleType",
    "ProtocolType",
    "create_module",
    "create_protocol",
]

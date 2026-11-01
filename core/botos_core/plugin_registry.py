"""Cached standard plugin discovery (disk scan once per process)."""

from __future__ import annotations

from botos_core.plugin_manager import PluginManager

_manager: PluginManager | None = None


def get_standard_plugin_manager() -> PluginManager:
    global _manager
    if _manager is None:
        _manager = PluginManager()
        _manager.discover_standard_plugins()
    return _manager

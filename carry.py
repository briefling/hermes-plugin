"""Process state that outlives a re-import of this plugin.

Hermes' forced plugin re-discovery (an update, ``hermes plugins enable``, a tool that rescans) imports the package again
as a fresh module and registers the NEW module's tools and hooks, while the running adapter, built by the previous
import, stays up when its code print did not change. Module globals would then split in two: the adapter fills the old
``_ADAPTERS`` and thread maps, the tools read the new, empty ones, and every tool answers « briefling is not connected for
this conversation » until the gateway restarts. :func:`carried` hands each import the same object.

The key is the package's directory, not the module name: two profiles with their own plugin copy keep their own state.
"""
from __future__ import annotations

import os
import sys
import types
from typing import Any, Callable, Dict, Tuple

_HOLDER = "_briefling_carried_state"  # a module in sys.modules: Hermes evicts hermes_plugins.* only


def _store() -> Dict[Tuple[str, str], Any]:
    holder = sys.modules.get(_HOLDER)
    if holder is None:
        holder = sys.modules.setdefault(_HOLDER, types.ModuleType(_HOLDER))
    return holder.__dict__.setdefault("state", {})


def carry_key(module_file: str, name: str) -> Tuple[str, str]:
    return (os.path.realpath(os.path.dirname(module_file)), name)


def carried(module_file: str, name: str, factory: Callable[[], Any]) -> Any:
    """The object ``name`` of the plugin copy holding ``module_file``: created once per process by ``factory``."""
    store, key = _store(), carry_key(module_file, name)
    if key not in store:
        store[key] = factory()
    return store[key]

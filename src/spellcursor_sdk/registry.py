"""Metadata-only discovery and explicit opt-in loading for third-party extensions."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import metadata
from typing import Any

from .trajectory import TrajectoryPlanner

PLANNER_ENTRY_POINT_GROUP = "spellcursor.planners"
ADDON_ENTRY_POINT_GROUP = "spellcursor.addons"


@dataclass(frozen=True, slots=True)
class EntryPointInfo:
    """Metadata descriptor for an installed extension entry point (unloaded)."""

    name: str
    value: str
    group: str
    distribution: str | None = None


def _select_group(group: str) -> tuple[metadata.EntryPoint, ...]:
    eps = metadata.entry_points()
    if hasattr(eps, "select"):
        return tuple(eps.select(group=group))
    return tuple(eps.get(group, ()))  # pragma: no cover


def _info_from_ep(ep: metadata.EntryPoint, group: str) -> EntryPointInfo:
    dist_name = ep.dist.name if getattr(ep, "dist", None) is not None else None
    return EntryPointInfo(
        name=ep.name,
        value=ep.value,
        group=group,
        distribution=dist_name,
    )


def discover_planners() -> tuple[EntryPointInfo, ...]:
    """List installed planner entry points without importing or executing plugin code."""
    entries = [_info_from_ep(ep, PLANNER_ENTRY_POINT_GROUP) for ep in _select_group(PLANNER_ENTRY_POINT_GROUP)]
    entries.sort(key=lambda item: (item.name, item.value))
    return tuple(entries)


def discover_addons() -> tuple[EntryPointInfo, ...]:
    """List installed addon entry points without importing or executing plugin code."""
    entries = [_info_from_ep(ep, ADDON_ENTRY_POINT_GROUP) for ep in _select_group(ADDON_ENTRY_POINT_GROUP)]
    entries.sort(key=lambda item: (item.name, item.value))
    return tuple(entries)


def load_planner(name: str, *args: Any, **kwargs: Any) -> TrajectoryPlanner:
    """Explicitly load and instantiate a named ``spellcursor.planners`` entry point."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("planner name must be a non-empty string")
    matches = [ep for ep in _select_group(PLANNER_ENTRY_POINT_GROUP) if ep.name == name]
    if not matches:
        raise LookupError(f"no planner entry point named {name!r} in group {PLANNER_ENTRY_POINT_GROUP!r}")
    target = matches[0].load()
    instance = target(*args, **kwargs) if callable(target) else target
    if not callable(getattr(instance, "plan", None)):
        raise TypeError(f"planner {name!r} does not implement plan(MotionRequest)")
    return instance


__all__ = [
    "ADDON_ENTRY_POINT_GROUP",
    "EntryPointInfo",
    "PLANNER_ENTRY_POINT_GROUP",
    "discover_addons",
    "discover_planners",
    "load_planner",
]

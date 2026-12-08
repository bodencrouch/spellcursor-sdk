# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Metadata-only discovery and explicit opt-in loading for third-party extensions.

``discover_planners()``, ``discover_addons()``, and ``discover_addon_manifests()``
read entry-point metadata without importing extension modules. ``load_planner()``
imports and invokes unsandboxed third-party Python code strictly on explicit caller
request and supports an optional ``allowed_distributions`` allowlist.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path, PurePosixPath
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


@dataclass(frozen=True, slots=True)
class AddonManifestRef:
    """Resolved path to a packaged declarative ``manifest.json`` without code import."""

    name: str
    value: str
    distribution: str | None
    path: Path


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


def _normalize_manifest_relpath(value: str) -> PurePosixPath | None:
    if not isinstance(value, str):
        return None
    candidate_raw = value.strip()
    if not candidate_raw or "\\" in candidate_raw or candidate_raw.startswith("/"):
        return None
    if ":" in candidate_raw:
        pkg_part, file_part = candidate_raw.split(":", 1)
        if not pkg_part or not file_part or ":" in file_part:
            return None
        candidate_raw = f"{pkg_part.replace('.', '/')}/{file_part.lstrip('/')}"
    posix = PurePosixPath(candidate_raw)
    if posix.is_absolute() or ".." in posix.parts or posix.name != "manifest.json":
        return None
    return posix


def _locate_manifest_path(ep: metadata.EntryPoint) -> Path | None:
    rel = _normalize_manifest_relpath(getattr(ep, "value", ""))
    dist = getattr(ep, "dist", None)
    if rel is None or dist is None or not hasattr(dist, "locate_file"):
        return None
    try:
        base = Path(dist.locate_file("")).resolve()
        located = Path(dist.locate_file(str(rel)))
        if located.is_symlink():
            return None
        resolved = located.resolve()
    except OSError:
        return None
    if base not in resolved.parents or not resolved.is_file():
        return None
    return resolved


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


def discover_addon_manifests() -> tuple[AddonManifestRef, ...]:
    """Resolve packaged ``manifest.json`` paths for ``spellcursor.addons`` entry points.

    Never imports extension Python modules; only entry points specifying a safe
    relative ``manifest.json`` path inside their installed distribution are returned.
    """
    refs: list[AddonManifestRef] = []
    for ep in _select_group(ADDON_ENTRY_POINT_GROUP):
        manifest_path = _locate_manifest_path(ep)
        if manifest_path is None:
            continue
        dist_name = ep.dist.name if getattr(ep, "dist", None) is not None else None
        refs.append(AddonManifestRef(ep.name, ep.value, dist_name, manifest_path))
    refs.sort(key=lambda item: (item.name, str(item.path)))
    return tuple(refs)


def load_planner(
    name: str,
    *args: Any,
    allowed_distributions: Collection[str] | None = None,
    **kwargs: Any,
) -> TrajectoryPlanner:
    """Explicitly load and instantiate a named ``spellcursor.planners`` entry point."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("planner name must be a non-empty string")
    matches = [ep for ep in _select_group(PLANNER_ENTRY_POINT_GROUP) if ep.name == name]
    if not matches:
        raise LookupError(f"no planner entry point named {name!r} in group {PLANNER_ENTRY_POINT_GROUP!r}")
    ep = matches[0]
    dist_name = ep.dist.name if getattr(ep, "dist", None) is not None else None
    if allowed_distributions is not None and dist_name not in allowed_distributions:
        raise PermissionError(f"planner {name!r} distribution {dist_name!r} is not in allowed_distributions")
    target = ep.load()
    instance = target(*args, **kwargs) if callable(target) else target
    if not callable(getattr(instance, "plan", None)):
        raise TypeError(f"planner {name!r} does not implement plan(MotionRequest)")
    return instance


__all__ = [
    "ADDON_ENTRY_POINT_GROUP",
    "AddonManifestRef",
    "EntryPointInfo",
    "PLANNER_ENTRY_POINT_GROUP",
    "discover_addon_manifests",
    "discover_addons",
    "discover_planners",
    "load_planner",
]

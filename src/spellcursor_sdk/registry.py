# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Zero-execution entry-point discovery for declarative Spellcursor addons.

``discover_addons()`` and ``discover_addon_manifests()`` inspect
``importlib.metadata`` entry points without importing or executing any
third-party Python module.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import metadata
from pathlib import Path, PurePosixPath

ADDON_ENTRY_POINT_GROUP = "spellcursor.addons"


@dataclass(frozen=True, slots=True)
class EntryPointInfo:
    """Metadata descriptor for an installed addon entry point (unloaded)."""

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


__all__ = [
    "ADDON_ENTRY_POINT_GROUP",
    "AddonManifestRef",
    "EntryPointInfo",
    "discover_addon_manifests",
    "discover_addons",
]

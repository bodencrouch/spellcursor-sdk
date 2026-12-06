# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Pure JSON validation and authoring helpers for declarative Spellcursor addon manifests."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any

SDK_PROTOCOL_VERSION = "1.0"
MANIFEST_VERSION = 1
MAX_MANIFEST_BYTES = 256 * 1024
MAX_ACTIONS_PER_ADDON = 64

_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
_SEMVER_RE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
_PLATFORM_NAMES = frozenset({"linux", "macos", "windows"})
_COMPATIBILITY = frozenset({"compatible", "incompatible", "unknown"})


class ManifestError(ValueError):
    """Raised when an addon manifest fails structural or policy validation."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ManifestError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value) or ".." in value:
        raise ManifestError(f"{label} must be a stable lowercase identifier")
    return value


def _non_empty_text(value: Any, label: str, max_len: int = 240) -> str:
    if not isinstance(value, str):
        raise ManifestError(f"{label} must be text")
    trimmed = value.strip()
    if not trimmed or len(trimmed) > max_len or any(ord(c) < 32 for c in trimmed):
        raise ManifestError(f"{label} must be 1..{max_len} printable characters")
    return trimmed


@dataclass(frozen=True, slots=True)
class AddonAction:
    """Declarative action entry inside an ``AddonManifest``."""

    id: str
    title: str
    description: str
    workflow: tuple[str, ...]
    default_shortcut: str | None = None
    section: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "workflow": list(self.workflow),
        }
        if self.section is not None:
            payload["section"] = self.section
        if self.default_shortcut is not None:
            payload["default_shortcut"] = self.default_shortcut
        return payload


@dataclass(frozen=True, slots=True)
class AddonManifest:
    """Declarative v1 addon manifest builder and serializer."""

    id: str
    name: str
    version: str
    actions: tuple[AddonAction, ...]
    supported_apps: tuple[str, ...] = ()
    platforms: tuple[tuple[str, str], ...] = ()

    def to_json(self) -> str:
        if len(dict(self.platforms)) != len(self.platforms):
            raise ManifestError("platforms contains duplicate entries")
        payload = {
            "manifest_version": MANIFEST_VERSION,
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "api_version": SDK_PROTOCOL_VERSION,
            "supported_apps": list(self.supported_apps),
            "platforms": dict(self.platforms),
            "actions": [a.to_dict() for a in self.actions],
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        validate_addon_manifest(raw)
        return raw

    def to_dict(self) -> dict[str, Any]:
        return validate_addon_manifest(self.to_json())


def validate_addon_manifest(raw: str) -> dict[str, Any]:
    """Validate declarative addon manifest JSON without filesystem or code execution."""
    if not isinstance(raw, str):
        raise ManifestError("manifest must be UTF-8 JSON text")
    encoded = raw.encode("utf-8")
    if len(encoded) > MAX_MANIFEST_BYTES:
        raise ManifestError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    try:
        parsed = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    except (ValueError, RecursionError) as exc:
        if isinstance(exc, ManifestError):
            raise
        raise ManifestError(f"manifest must be valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ManifestError("manifest root must be an object")

    required_keys = {
        "manifest_version",
        "id",
        "name",
        "version",
        "api_version",
        "supported_apps",
        "platforms",
        "actions",
    }
    optional_keys = {"message_provider"}
    if not required_keys <= parsed.keys() or parsed.keys() - required_keys - optional_keys:
        raise ManifestError("manifest contains missing or unsupported top-level keys")

    if type(parsed["manifest_version"]) is not int or parsed["manifest_version"] != MANIFEST_VERSION:
        raise ManifestError(f"manifest_version must be {MANIFEST_VERSION}")
    addon_id = _identifier(parsed["id"], "id")
    _non_empty_text(parsed["name"], "name", max_len=128)
    version = parsed["version"]
    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        raise ManifestError("version must use major.minor.patch semantic versioning")
    if parsed["api_version"] != SDK_PROTOCOL_VERSION:
        raise ManifestError(f"api_version must be {SDK_PROTOCOL_VERSION}")

    apps = parsed["supported_apps"]
    if not isinstance(apps, list) or len(apps) > 128 or any(not isinstance(a, str) for a in apps):
        raise ManifestError("supported_apps must be an array of at most 128 strings")
    norm_apps = [_identifier(a, "supported_apps[]") for a in apps]
    if len(set(norm_apps)) != len(norm_apps):
        raise ManifestError("supported_apps contains duplicate identifiers")

    platforms = parsed["platforms"]
    if not isinstance(platforms, dict) or platforms.keys() - _PLATFORM_NAMES:
        raise ManifestError("platforms may contain only linux, macos, and windows")
    for name, status in platforms.items():
        if status not in _COMPATIBILITY:
            raise ManifestError(f"invalid compatibility status for {name}")

    actions = parsed["actions"]
    if not isinstance(actions, list) or len(actions) > MAX_ACTIONS_PER_ADDON:
        raise ManifestError(f"actions must be a list of at most {MAX_ACTIONS_PER_ADDON} entries")
    seen_actions: set[str] = set()
    for idx, action in enumerate(actions):
        where = f"actions[{idx}]"
        if not isinstance(action, dict):
            raise ManifestError(f"{where} must be an object")
        req_action = {"id", "title", "description", "workflow"}
        opt_action = {"default_shortcut", "target_roles", "reaction_label", "section"}
        if not req_action <= action.keys() or action.keys() - req_action - opt_action:
            raise ManifestError(f"{where} contains missing or unsupported keys")
        action_id = _identifier(action["id"], f"{where}.id")
        if not action_id.startswith(addon_id + "."):
            raise ManifestError(f"{where}.id must be namespaced beneath {addon_id}")
        if action_id in seen_actions:
            raise ManifestError(f"duplicate action id: {action_id}")
        seen_actions.add(action_id)
        _non_empty_text(action["title"], f"{where}.title", max_len=128)
        _non_empty_text(action["description"], f"{where}.description", max_len=512)
        workflow = action["workflow"]
        if (
            not isinstance(workflow, list)
            or not 1 <= len(workflow) <= 16
            or any(not isinstance(step, str) or not step.strip() for step in workflow)
        ):
            raise ManifestError(f"{where}.workflow must contain 1 to 16 non-empty action ids")

    return parsed


__all__ = [
    "AddonAction",
    "AddonManifest",
    "MANIFEST_VERSION",
    "MAX_ACTIONS_PER_ADDON",
    "MAX_MANIFEST_BYTES",
    "ManifestError",
    "SDK_PROTOCOL_VERSION",
    "validate_addon_manifest",
]

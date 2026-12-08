# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Pure JSON validation, capability contracts, and authoring helpers for Spellcursor addons."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from types import MappingProxyType
from typing import Any

SDK_PROTOCOL_VERSION = "1.0"
MANIFEST_VERSION = 1
MESSAGE_PROVIDER_VERSION = 1
CAPABILITY_CONTRACT_VERSION = "1.0"
MAX_MANIFEST_BYTES = 256 * 1024
MAX_ACTIONS_PER_ADDON = 64

TEXT_LIMITS = MappingProxyType({
    "name": 96,
    "title": 72,
    "description": 320,
    "section": 96,
    "default_shortcut": 64,
    "reaction_label": 72,
})

_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
_PROVIDER_KEY_RE = re.compile(r"[a-z][a-z0-9-]{0,31}")
_SEMVER_RE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
_API_COMPAT_RE = re.compile(r"1\.(0|[1-9]\d*)")
_PLATFORM_NAMES = frozenset({"linux", "macos", "windows"})
_COMPATIBILITY = frozenset({"compatible", "incompatible", "unknown"})


class ManifestError(ValueError):
    """Raised when an addon manifest fails structural or policy validation."""


@dataclass(frozen=True, slots=True)
class OperationCapability:
    """Describes a Spellcursor-owned operation, not a grant to extension code.

    Effects describe what Spellcursor may do after explicit action invocation. No
    operation returns the user's data to a package. User interfaces may allow
    further choices; this metadata does not replace those choices or consent.
    """

    operation: str
    effects: tuple[str, ...]
    description: str


OPERATION_CAPABILITIES = MappingProxyType({
    item.operation: item for item in (
        OperationCapability(
            "spellcursor.accessibility.open",
            ("accessibility.ui",),
            "Open host-owned frozen and opt-in live accessibility tools. No capture, pixels or data are granted to the package; live capture requires separate per-run confirmation in the host.",
        ),
        OperationCapability(
            "spellcursor.capture.toggle",
            ("capture.control",),
            "Pause or resume Spellcursor observation capture.",
        ),
        OperationCapability(
            "spellcursor.selection.mode",
            ("selection.control",),
            "Enter Spellcursor selection mode.",
        ),
        OperationCapability(
            "spellcursor.pass_through",
            ("selection.control",),
            "Leave selection mode and pass input through.",
        ),
        OperationCapability(
            "spellcursor.copy_selected",
            ("clipboard.write",),
            "Spellcursor copies selected text to the system clipboard.",
        ),
        OperationCapability(
            "spellcursor.export_selected",
            ("export.dialog",),
            "Open Spellcursor's selected-observation JSON save dialog.",
        ),
        OperationCapability(
            "spellcursor.message.notes",
            ("notes.ui",),
            "Open the focused message's private notes in Spellcursor.",
        ),
        OperationCapability(
            "spellcursor.notes.tags",
            ("notes.ui",),
            "Open Spellcursor's notes and tags interface.",
        ),
        OperationCapability(
            "spellcursor.history.open",
            ("history.ui",),
            "Open Spellcursor's local observation history interface.",
        ),
        OperationCapability(
            "spellcursor.snapshot.capture",
            ("snapshot.ui",),
            "Open Spellcursor's snapshot interface and start screen capture.",
        ),
        OperationCapability(
            "spellcursor.reduce_motion.toggle",
            ("appearance.control",),
            "Toggle Spellcursor's reduced motion setting.",
        ),
        OperationCapability(
            "spellcursor.quit",
            ("application.close",),
            "Ask Spellcursor to close.",
        ),
    )
})

BUILTIN_ACTION_IDS: frozenset[str] = frozenset(OPERATION_CAPABILITIES)


@dataclass(frozen=True, slots=True)
class CapabilityReport:
    """Review metadata only: it is neither persisted consent nor enforcement."""

    contract_version: str
    operations: tuple[OperationCapability, ...]
    effects: tuple[str, ...]
    executes_package_code: bool = False
    exposes_data_to_package: bool = False


def is_compatible_api_version(version: Any) -> bool:
    """Return True if ``version`` falls within the compatible ``1.x`` protocol family."""
    return isinstance(version, str) and bool(_API_COMPAT_RE.fullmatch(version))


def describe_workflow(workflow: tuple[str, ...] | list[str]) -> CapabilityReport:
    """Describe ordered operations and their unique effects, failing closed.

    Duplicates remain in operations because repeated toggles have different
    behavior from a single invocation. No operation is run by this function.
    """
    if not isinstance(workflow, (tuple, list)) or not 1 <= len(workflow) <= 16:
        raise ManifestError("workflow must contain 1 to 16 built-in action ids")
    if any(
        not isinstance(item, str)
        or item not in BUILTIN_ACTION_IDS
        or item not in OPERATION_CAPABILITIES
        for item in workflow
    ):
        raise ManifestError("workflow contains an operation outside the SDK contract")
    operations = tuple(OPERATION_CAPABILITIES[item] for item in workflow)
    effects = tuple(sorted({effect for item in operations for effect in item.effects}))
    return CapabilityReport(CAPABILITY_CONTRACT_VERSION, operations, effects)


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


def _has_control_char(value: str) -> bool:
    return any(ord(c) < 32 or 0x7F <= ord(c) <= 0x9F for c in value)


def _non_empty_text(value: Any, label: str, max_len: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise ManifestError(f"{label} must be non-empty text of at most {max_len} characters")
    if _has_control_char(value):
        raise ManifestError(f"{label} contains a control character")
    return value.strip()


def validate_message_provider(declaration: Any) -> dict[str, Any]:
    """Validate declarative message-provider metadata without code execution."""
    expected = {
        "version",
        "key",
        "display_name",
        "source_name",
        "identity_name",
        "application_names",
        "row_prefix",
        "row_separator",
        "component_kinds",
        "conversation_component",
        "message_component",
        "field_prefixes",
        "viewport_roles",
    }
    if not isinstance(declaration, dict) or set(declaration) != expected:
        raise ManifestError("message provider has invalid fields")
    if type(declaration["version"]) is not int or declaration["version"] != MESSAGE_PROVIDER_VERSION:
        raise ManifestError("unsupported message provider version")

    def text(value: Any, limit: int = 128) -> str:
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > limit
            or _has_control_char(value)
        ):
            raise ManifestError("invalid message provider text")
        return value

    key = text(declaration["key"], 32)
    if not _PROVIDER_KEY_RE.fullmatch(key):
        raise ManifestError("invalid message provider key")
    text(declaration["display_name"], 96)
    source_name = text(declaration["source_name"])
    if not source_name.startswith(key + "-"):
        raise ManifestError("message source must be namespaced to its provider")
    text(declaration["identity_name"])
    text(declaration["row_prefix"])
    row_separator = text(declaration["row_separator"], 1)
    if row_separator.isalnum() or row_separator.isspace():
        raise ManifestError("row separator must be punctuation")

    def strings(value: Any, limit: int = 16) -> tuple[str, ...]:
        if not isinstance(value, list) or not 1 <= len(value) <= limit:
            raise ManifestError("invalid message provider list")
        result = tuple(text(item, 96) for item in value)
        if len({item.casefold() for item in result}) != len(result):
            raise ManifestError("duplicate message provider values")
        return result

    strings(declaration["application_names"])
    kinds = declaration["component_kinds"]
    if (
        not isinstance(kinds, list)
        or not 2 <= len(kinds) <= 8
        or any(kind not in ("digits", "token") for kind in kinds)
    ):
        raise ManifestError("invalid row identity components")
    for field in ("conversation_component", "message_component"):
        value = declaration[field]
        if type(value) is not int or not 0 <= value < len(kinds):
            raise ManifestError("invalid row identity component index")
    if declaration["conversation_component"] == declaration["message_component"]:
        raise ManifestError("conversation and message components must differ")

    fields = declaration["field_prefixes"]
    if not isinstance(fields, dict) or set(fields) != {"text", "author", "source_time"}:
        raise ManifestError("invalid message field mappings")
    normalized_fields = tuple(
        (
            field,
            strings(prefix, 8) if field == "text" and isinstance(prefix, list) else (text(prefix),),
        )
        for field, prefix in fields.items()
    )
    prefixes = [prefix for _, group in normalized_fields for prefix in group]
    if len(set(prefixes)) != len(prefixes):
        raise ManifestError("message field prefixes must differ")
    strings(declaration["viewport_roles"])
    return declaration


@dataclass(frozen=True, slots=True)
class AddonAction:
    """Declarative action entry inside an ``AddonManifest``."""

    id: str
    title: str
    description: str
    workflow: tuple[str, ...]
    default_shortcut: str | None = None
    section: str | None = None
    target_roles: tuple[str, ...] = ()
    reaction_label: str | None = None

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
        if self.target_roles or self.reaction_label is not None:
            payload["target_roles"] = list(self.target_roles)
            payload["reaction_label"] = self.reaction_label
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
    message_provider: dict[str, Any] | None = None

    def to_json(self) -> str:
        if len(dict(self.platforms)) != len(self.platforms):
            raise ManifestError("platforms contains duplicate entries")
        payload: dict[str, Any] = {
            "manifest_version": MANIFEST_VERSION,
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "api_version": SDK_PROTOCOL_VERSION,
            "supported_apps": list(self.supported_apps),
            "platforms": dict(self.platforms),
            "actions": [a.to_dict() for a in self.actions],
        }
        if self.message_provider is not None:
            payload["message_provider"] = self.message_provider
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        validate_addon_manifest(raw)
        return raw

    def to_dict(self) -> dict[str, Any]:
        return json.loads(self.to_json())


def validate_addon_manifest(
    raw: str | bytes,
    *,
    allow_reserved_namespace: bool = False,
) -> dict[str, Any]:
    """Validate declarative addon manifest JSON without filesystem or code execution."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ManifestError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
        try:
            text_raw = raw.decode("utf-8")
        except UnicodeError as exc:
            raise ManifestError(f"manifest is not valid UTF-8 JSON: {exc}") from exc
    elif isinstance(raw, str):
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ManifestError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
        try:
            encoded = raw.encode("utf-8")
        except UnicodeError as exc:
            raise ManifestError("manifest must be UTF-8 JSON text") from exc
        if len(encoded) > MAX_MANIFEST_BYTES:
            raise ManifestError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
        text_raw = raw
    else:
        raise ManifestError("manifest must be UTF-8 JSON text")

    try:
        parsed = json.loads(text_raw, object_pairs_hook=_reject_duplicate_keys)
    except (ValueError, RecursionError) as exc:
        if isinstance(exc, ManifestError):
            raise
        raise ManifestError(f"manifest is not valid JSON: {exc}") from exc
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
    if not allow_reserved_namespace and (addon_id == "spellcursor" or addon_id.startswith("spellcursor.")):
        raise ManifestError("package identity uses the reserved spellcursor.* namespace")
    _non_empty_text(parsed["name"], "name", max_len=TEXT_LIMITS["name"])

    version = parsed["version"]
    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        raise ManifestError("version must use major.minor.patch semantic versioning")
    if not is_compatible_api_version(parsed["api_version"]):
        raise ManifestError(f"api_version must be compatible with {SDK_PROTOCOL_VERSION} (1.x)")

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
        if not isinstance(status, str) or status not in _COMPATIBILITY:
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
        _non_empty_text(action["title"], f"{where}.title", max_len=TEXT_LIMITS["title"])
        _non_empty_text(action["description"], f"{where}.description", max_len=TEXT_LIMITS["description"])
        if "section" in action:
            _non_empty_text(action["section"], f"{where}.section", max_len=TEXT_LIMITS["section"])
        if "default_shortcut" in action and action["default_shortcut"] is not None:
            _non_empty_text(
                action["default_shortcut"],
                f"{where}.default_shortcut",
                max_len=TEXT_LIMITS["default_shortcut"],
            )

        workflow = action["workflow"]
        if not isinstance(workflow, list) or not 1 <= len(workflow) <= 16:
            raise ManifestError(f"{where}.workflow must contain 1 to 16 built-in action ids")
        if any(not isinstance(step, str) or step not in BUILTIN_ACTION_IDS for step in workflow):
            raise ManifestError(
                f"{where}.workflow contains an action outside Spellcursor's built-in allowlist"
            )

        if ("target_roles" in action) != ("reaction_label" in action):
            raise ManifestError(f"{where}: target_roles and reaction_label must be provided together")
        if "target_roles" in action:
            roles = action["target_roles"]
            if (
                not isinstance(roles, list)
                or not 1 <= len(roles) <= 16
                or any(
                    not isinstance(role, str)
                    or not role.strip()
                    or len(role) > 64
                    or _has_control_char(role)
                    for role in roles
                )
            ):
                raise ManifestError(f"{where}.target_roles must contain 1 to 16 non-empty roles")
            norm_roles = [role.strip().casefold() for role in roles]
            if len(set(norm_roles)) != len(norm_roles):
                raise ManifestError(f"{where}.target_roles contains duplicate roles")
            _non_empty_text(
                action["reaction_label"],
                f"{where}.reaction_label",
                max_len=TEXT_LIMITS["reaction_label"],
            )

    if "message_provider" in parsed:
        provider = validate_message_provider(parsed["message_provider"])
        if provider["key"] not in norm_apps:
            raise ManifestError("message provider key must be declared in supported_apps")

    return parsed


__all__ = [
    "AddonAction",
    "AddonManifest",
    "BUILTIN_ACTION_IDS",
    "CAPABILITY_CONTRACT_VERSION",
    "CapabilityReport",
    "MANIFEST_VERSION",
    "MAX_ACTIONS_PER_ADDON",
    "MAX_MANIFEST_BYTES",
    "MESSAGE_PROVIDER_VERSION",
    "ManifestError",
    "OPERATION_CAPABILITIES",
    "OperationCapability",
    "SDK_PROTOCOL_VERSION",
    "TEXT_LIMITS",
    "describe_workflow",
    "is_compatible_api_version",
    "validate_addon_manifest",
    "validate_message_provider",
]

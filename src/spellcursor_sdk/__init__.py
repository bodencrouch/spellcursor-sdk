# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Open declarative addon protocol and Python SDK for Spellcursor."""

from .manifest import (
    BUILTIN_ACTION_IDS,
    CAPABILITY_CONTRACT_VERSION,
    MANIFEST_VERSION,
    MAX_ACTIONS_PER_ADDON,
    MAX_MANIFEST_BYTES,
    MESSAGE_PROVIDER_VERSION,
    OPERATION_CAPABILITIES,
    SDK_PROTOCOL_VERSION,
    TEXT_LIMITS,
    AddonAction,
    AddonManifest,
    CapabilityReport,
    ManifestError,
    OperationCapability,
    describe_workflow,
    is_compatible_api_version,
    validate_addon_manifest,
    validate_message_provider,
)
from .registry import (
    ADDON_ENTRY_POINT_GROUP,
    AddonManifestRef,
    EntryPointInfo,
    discover_addon_manifests,
    discover_addons,
)

__all__ = [
    "ADDON_ENTRY_POINT_GROUP",
    "AddonAction",
    "AddonManifest",
    "AddonManifestRef",
    "BUILTIN_ACTION_IDS",
    "CAPABILITY_CONTRACT_VERSION",
    "CapabilityReport",
    "EntryPointInfo",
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
    "discover_addon_manifests",
    "discover_addons",
    "is_compatible_api_version",
    "validate_addon_manifest",
    "validate_message_provider",
]

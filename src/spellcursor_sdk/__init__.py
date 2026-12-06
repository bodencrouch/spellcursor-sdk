# Copyright (C) 2026 Boden Crouch
# SPDX-License-Identifier: MIT

"""Open protocol and Python SDK for Spellcursor extensions."""

from .manifest import (
    MANIFEST_VERSION,
    MAX_ACTIONS_PER_ADDON,
    MAX_MANIFEST_BYTES,
    SDK_PROTOCOL_VERSION,
    AddonAction,
    AddonManifest,
    ManifestError,
    validate_addon_manifest,
)
from .registry import (
    ADDON_ENTRY_POINT_GROUP,
    PLANNER_ENTRY_POINT_GROUP,
    EntryPointInfo,
    discover_addons,
    discover_planners,
    load_planner,
)
from .testing import assert_valid_planner
from .trajectory import (
    MAX_COORDINATE,
    MAX_DURATION_S,
    MAX_SAMPLES,
    MIN_DURATION_S,
    MotionRequest,
    MotionSession,
    MotionState,
    Point,
    ReferencePlanner,
    ScreenBounds,
    TimedPoint,
    Trajectory,
    TrajectoryPlanner,
)

__all__ = [
    "ADDON_ENTRY_POINT_GROUP",
    "AddonAction",
    "AddonManifest",
    "EntryPointInfo",
    "MANIFEST_VERSION",
    "MAX_ACTIONS_PER_ADDON",
    "MAX_COORDINATE",
    "MAX_DURATION_S",
    "MAX_MANIFEST_BYTES",
    "MAX_SAMPLES",
    "MIN_DURATION_S",
    "ManifestError",
    "MotionRequest",
    "MotionSession",
    "MotionState",
    "PLANNER_ENTRY_POINT_GROUP",
    "Point",
    "ReferencePlanner",
    "SDK_PROTOCOL_VERSION",
    "ScreenBounds",
    "TimedPoint",
    "Trajectory",
    "TrajectoryPlanner",
    "assert_valid_planner",
    "discover_addons",
    "discover_planners",
    "load_planner",
    "validate_addon_manifest",
]

"""Unit tests for the standalone Spellcursor SDK."""

from __future__ import annotations

from dataclasses import replace
from importlib import metadata
import math
import unittest
from unittest.mock import patch

from spellcursor_sdk import (
    ADDON_ENTRY_POINT_GROUP,
    PLANNER_ENTRY_POINT_GROUP,
    AddonAction,
    AddonManifest,
    EntryPointInfo,
    ManifestError,
    MotionRequest,
    MotionSession,
    MotionState,
    Point,
    ReferencePlanner,
    ScreenBounds,
    TimedPoint,
    Trajectory,
    assert_valid_planner,
    discover_addons,
    discover_planners,
    load_planner,
    validate_addon_manifest,
)


class _FakeEntryPoint:
    def __init__(self, name: str, value: str, obj) -> None:
        self.name = name
        self.value = value
        self._obj = obj
        self.dist = type("_Dist", (), {"name": "example-pkg"})()

    def load(self):
        return self._obj


class _FakeEntryPoints:
    def __init__(self, mapping: dict[str, list[_FakeEntryPoint]]) -> None:
        self._mapping = mapping

    def select(self, *, group: str):
        return tuple(self._mapping.get(group, ()))


class SdkTests(unittest.TestCase):
    def test_reference_planner_and_contract_helper(self) -> None:
        planner = ReferencePlanner()
        assert_valid_planner(planner, trials=30, seed=42)

        req = MotionRequest(Point(0, 0), Point(200, 100), ScreenBounds(0, 0, 500, 500), duration_s=0.4)
        traj = planner.plan(req)
        session = MotionSession(traj)
        self.assertEqual(session.state, MotionState.READY)
        self.assertEqual(session.poll(0.0).position, req.start)
        self.assertEqual(session.state, MotionState.RUNNING)
        self.assertEqual(session.poll(0.4).position, req.end)
        self.assertEqual(session.state, MotionState.COMPLETED)

    def test_trajectory_validation_rejects_bad_inputs(self) -> None:
        bounds = ScreenBounds(0, 0, 100, 100)
        req = MotionRequest(Point(0, 0), Point(10, 10), bounds, duration_s=0.2)
        with self.assertRaises(ValueError):
            Point(math.nan, 0)
        with self.assertRaises(ValueError):
            ScreenBounds(10, 0, 5, 10)
        with self.assertRaises(ValueError):
            replace(req, end=Point(101, 0))
        with self.assertRaises(ValueError):
            Trajectory(req, (TimedPoint(0.0, Point(0, 0)), TimedPoint(0.2, Point(9, 9))))

    def test_manifest_round_trip_and_rejection(self) -> None:
        manifest = AddonManifest(
            id="example.sample",
            name="Sample Addon",
            version="0.1.0",
            supported_apps=("sample_app",),
            platforms=(("linux", "compatible"),),
            actions=(
                AddonAction(
                    id="example.sample.ping",
                    title="Ping",
                    description="Sample action.",
                    workflow=("spellcursor.selection.mode",),
                ),
            ),
        )
        raw = manifest.to_json()
        parsed = validate_addon_manifest(raw)
        self.assertEqual(parsed["id"], "example.sample")

        with self.assertRaises(ManifestError):
            validate_addon_manifest('{"id": "a", "id": "b"}')
        with self.assertRaises(ManifestError):
            validate_addon_manifest('{"manifest_version": 1}')

    def test_registry_discovery_and_explicit_loading(self) -> None:
        fake_eps = _FakeEntryPoints({
            PLANNER_ENTRY_POINT_GROUP: [_FakeEntryPoint("baseline", "pkg:Ref", ReferencePlanner)],
            ADDON_ENTRY_POINT_GROUP: [_FakeEntryPoint("sample", "pkg:manifest", object())],
        })
        with patch.object(metadata, "entry_points", return_value=fake_eps):
            planners = discover_planners()
            self.assertEqual(
                planners,
                (EntryPointInfo("baseline", "pkg:Ref", PLANNER_ENTRY_POINT_GROUP, "example-pkg"),),
            )
            addons = discover_addons()
            self.assertEqual(len(addons), 1)

            loaded = load_planner("baseline")
            self.assertIsInstance(loaded, ReferencePlanner)
            with self.assertRaises(LookupError):
                load_planner("missing")

        bad_eps = _FakeEntryPoints({
            PLANNER_ENTRY_POINT_GROUP: [_FakeEntryPoint("broken", "pkg:Bad", object)],
        })
        with patch.object(metadata, "entry_points", return_value=bad_eps):
            with self.assertRaises(TypeError):
                load_planner("broken")

    def test_load_planner_respects_allowed_distributions(self) -> None:
        loaded = {"called": False}

        class _GuardedEP(_FakeEntryPoint):
            def load(self):
                loaded["called"] = True
                return super().load()

        fake_eps = _FakeEntryPoints({
            PLANNER_ENTRY_POINT_GROUP: [_GuardedEP("baseline", "pkg:Ref", ReferencePlanner)],
        })
        with patch.object(metadata, "entry_points", return_value=fake_eps):
            with self.assertRaises(PermissionError):
                load_planner("baseline", allowed_distributions=("trusted-pkg",))
            self.assertFalse(loaded["called"])

            planner = load_planner("baseline", allowed_distributions=("example-pkg",))
            self.assertIsInstance(planner, ReferencePlanner)
            self.assertTrue(loaded["called"])


if __name__ == "__main__":
    unittest.main()

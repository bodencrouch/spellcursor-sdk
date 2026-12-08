"""Unit and contract failure-mode tests for the standalone Spellcursor SDK."""

from __future__ import annotations

from dataclasses import replace
from importlib import metadata
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from spellcursor_sdk import (
    ADDON_ENTRY_POINT_GROUP,
    BUILTIN_ACTION_IDS,
    CAPABILITY_CONTRACT_VERSION,
    OPERATION_CAPABILITIES,
    PLANNER_ENTRY_POINT_GROUP,
    TEXT_LIMITS,
    AddonAction,
    AddonManifest,
    AddonManifestRef,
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
    describe_workflow,
    discover_addon_manifests,
    discover_addons,
    discover_planners,
    is_compatible_api_version,
    load_planner,
    validate_addon_manifest,
    validate_message_provider,
)


EXAMPLE_PROVIDER = {
    "version": 1,
    "key": "example-chat",
    "display_name": "ExampleChat",
    "source_name": "example-chat-accessibility",
    "identity_name": "exposed-message-id",
    "application_names": ["ExampleChat"],
    "row_prefix": "chat-messages-",
    "row_separator": "-",
    "component_kinds": ["digits", "digits"],
    "conversation_component": 0,
    "message_component": 1,
    "field_prefixes": {
        "text": ["message-content-"],
        "author": "message-username-",
        "source_time": "message-timestamp-",
    },
    "viewport_roles": ["scroll pane", "list"],
}


class _FakeEntryPoint:
    def __init__(self, name: str, value: str, obj, dist=None) -> None:
        self.name = name
        self.value = value
        self._obj = obj
        self.dist = dist if dist is not None else type("_Dist", (), {"name": "example-pkg"})()

    def load(self):
        return self._obj


class _FakeEntryPoints:
    def __init__(self, mapping: dict[str, list[_FakeEntryPoint]]) -> None:
        self._mapping = mapping

    def select(self, *, group: str):
        return tuple(self._mapping.get(group, ()))


def _sample_manifest(**overrides) -> AddonManifest:
    base = dict(
        id="example.sample",
        name="Sample Addon",
        version="0.2.0",
        supported_apps=("example-chat",),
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
    base.update(overrides)
    return AddonManifest(**base)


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

    def test_manifest_round_trip_and_strict_limits(self) -> None:
        manifest = _sample_manifest(message_provider=EXAMPLE_PROVIDER)
        raw = manifest.to_json()
        parsed = validate_addon_manifest(raw)
        self.assertEqual(parsed["id"], "example.sample")
        self.assertEqual(parsed["message_provider"]["key"], "example-chat")
        self.assertEqual(validate_addon_manifest(raw.encode("utf-8"))["id"], "example.sample")

        with self.assertRaises(ManifestError):
            validate_addon_manifest('{"id": "a", "id": "b"}')
        with self.assertRaises(ManifestError):
            validate_addon_manifest('{"manifest_version": 1}')

        # Host-parity text limits & control-character rejection.
        for field, max_len in (("name", TEXT_LIMITS["name"]),):
            bad = manifest.to_dict()
            bad[field] = "x" * (max_len + 1)
            with self.assertRaises(ManifestError):
                validate_addon_manifest(json.dumps(bad))

        for field, max_len in (("title", TEXT_LIMITS["title"]), ("description", TEXT_LIMITS["description"])):
            bad = manifest.to_dict()
            bad["actions"][0][field] = "x" * (max_len + 1)
            with self.assertRaises(ManifestError):
                validate_addon_manifest(json.dumps(bad))

    def test_manifest_rejects_unknown_workflow_bad_reactions_and_spoofed_namespace(self) -> None:
        data = _sample_manifest().to_dict()

        bad_workflow = json.loads(json.dumps(data))
        bad_workflow["actions"][0]["workflow"] = ["shell.exec"]
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(bad_workflow))

        unpaired = json.loads(json.dumps(data))
        unpaired["actions"][0]["target_roles"] = ["list item"]
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(unpaired))

        dup_roles = json.loads(json.dumps(data))
        dup_roles["actions"][0]["target_roles"] = ["Row", "row"]
        dup_roles["actions"][0]["reaction_label"] = "Open"
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(dup_roles))

        spoofed = json.loads(json.dumps(data))
        spoofed["id"] = "spellcursor.fake"
        spoofed["actions"][0]["id"] = "spellcursor.fake.run"
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(spoofed))
        self.assertEqual(
            validate_addon_manifest(json.dumps(spoofed), allow_reserved_namespace=True)["id"],
            "spellcursor.fake",
        )

    def test_api_version_compatibility_and_message_provider_checks(self) -> None:
        self.assertTrue(is_compatible_api_version("1.0"))
        self.assertTrue(is_compatible_api_version("1.3"))
        for invalid in ("2.0", "0.9", "1", "1.0.0", 1.0, None):
            self.assertFalse(is_compatible_api_version(invalid))

        data = _sample_manifest().to_dict()
        data["api_version"] = "1.2"
        self.assertEqual(validate_addon_manifest(json.dumps(data))["api_version"], "1.2")
        data["api_version"] = "2.0"
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(data))

        self.assertEqual(validate_message_provider(EXAMPLE_PROVIDER)["key"], "example-chat")
        with self.assertRaises(ManifestError):
            validate_message_provider({"garbage": 1})
        bad_provider = dict(EXAMPLE_PROVIDER, source_name="other-accessibility")
        with self.assertRaises(ManifestError):
            validate_message_provider(bad_provider)

        mismatched = _sample_manifest(supported_apps=("different-app",)).to_dict()
        mismatched["message_provider"] = EXAMPLE_PROVIDER
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(mismatched))

    def test_describe_workflow_covers_all_builtin_operations(self) -> None:
        self.assertEqual(set(OPERATION_CAPABILITIES), set(BUILTIN_ACTION_IDS))
        report = describe_workflow(["spellcursor.copy_selected", "spellcursor.message.notes"])
        self.assertEqual(report.contract_version, CAPABILITY_CONTRACT_VERSION)
        self.assertEqual(report.effects, ("clipboard.write", "notes.ui"))
        self.assertFalse(report.executes_package_code)
        self.assertFalse(report.exposes_data_to_package)
        with self.assertRaises(ManifestError):
            describe_workflow(["unknown.op"])

    def test_registry_discovery_and_addon_manifest_resolution_never_import_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "example_pkg"
            pkg.mkdir()
            manifest_path = pkg / "manifest.json"
            manifest_path.write_text(_sample_manifest().to_json(), encoding="utf-8")
            (pkg / "__init__.py").write_text("raise AssertionError('must not import')\n", encoding="utf-8")
            secret = root / "outside.json"
            secret.write_text("{}", encoding="utf-8")
            link = pkg / "symlink_dir"
            link.mkdir()
            (link / "manifest.json").symlink_to(secret)

            class _TempDist:
                name = "example-pkg"

                def locate_file(self, rel: str):
                    return root / rel

            class _NoLoadEP(_FakeEntryPoint):
                def load(self):
                    raise AssertionError("addon entry point must never be loaded")

            fake_eps = _FakeEntryPoints({
                PLANNER_ENTRY_POINT_GROUP: [_FakeEntryPoint("baseline", "pkg:Ref", ReferencePlanner)],
                ADDON_ENTRY_POINT_GROUP: [
                    _NoLoadEP("example.sample", "example_pkg/manifest.json", None, dist=_TempDist()),
                    _NoLoadEP("escape", "../outside.json", None, dist=_TempDist()),
                    _NoLoadEP("symlink", "example_pkg/symlink_dir/manifest.json", None, dist=_TempDist()),
                    _NoLoadEP("code_obj", "example_pkg:PluginClass", None, dist=_TempDist()),
                ],
            })
            with patch.object(metadata, "entry_points", return_value=fake_eps):
                planners = discover_planners()
                self.assertEqual(
                    planners,
                    (EntryPointInfo("baseline", "pkg:Ref", PLANNER_ENTRY_POINT_GROUP, "example-pkg"),),
                )
                addons = discover_addons()
                self.assertEqual(len(addons), 4)
                refs = discover_addon_manifests()
                self.assertEqual(
                    refs,
                    (AddonManifestRef("example.sample", "example_pkg/manifest.json", "example-pkg", manifest_path.resolve()),),
                )

                loaded = load_planner("baseline")
                self.assertIsInstance(loaded, ReferencePlanner)
                with self.assertRaises(LookupError):
                    load_planner("missing")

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

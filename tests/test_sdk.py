"""Unit and contract failure-mode tests for the standalone Spellcursor SDK."""

from __future__ import annotations

from importlib import metadata
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from spellcursor_sdk import (
    ADDON_ENTRY_POINT_GROUP,
    BUILTIN_ACTION_IDS,
    CAPABILITY_CONTRACT_VERSION,
    OPERATION_CAPABILITIES,
    TEXT_LIMITS,
    AddonAction,
    AddonManifest,
    AddonManifestRef,
    EntryPointInfo,
    ManifestError,
    describe_workflow,
    discover_addon_manifests,
    discover_addons,
    is_compatible_api_version,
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
    def __init__(self, name: str, value: str, dist=None) -> None:
        self.name = name
        self.value = value
        self.dist = dist if dist is not None else type("_Dist", (), {"name": "example-pkg"})()

    def load(self):
        raise AssertionError("addon entry point must never be loaded")


class _FakeEntryPoints:
    def __init__(self, mapping: dict[str, list[_FakeEntryPoint]]) -> None:
        self._mapping = mapping

    def select(self, *, group: str):
        return tuple(self._mapping.get(group, ()))


def _sample_manifest(**overrides) -> AddonManifest:
    base = dict(
        id="example.sample",
        name="Sample Addon",
        version="0.3.0",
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

        bad_name = manifest.to_dict()
        bad_name["name"] = "x" * (TEXT_LIMITS["name"] + 1)
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(bad_name))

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

    def test_registry_addon_manifest_resolution_never_imports_code(self) -> None:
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
            other_pkg = root / "other_pkg"
            other_pkg.mkdir()
            (other_pkg / "manifest.json").write_text(_sample_manifest().to_json(), encoding="utf-8")
            (pkg / "dir_link").symlink_to(other_pkg, target_is_directory=True)

            class _TempDist:
                name = "example-pkg"
                files = ["example_pkg/manifest.json", "example_pkg/symlink_dir/manifest.json", "example_pkg/dir_link/manifest.json"]

                def locate_file(self, rel: str):
                    return root / rel

            fake_eps = _FakeEntryPoints({
                ADDON_ENTRY_POINT_GROUP: [
                    _FakeEntryPoint("example.sample", "example_pkg/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("escape", "../outside.json", dist=_TempDist()),
                    _FakeEntryPoint("symlink", "example_pkg/symlink_dir/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("parent_symlink", "example_pkg/dir_link/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("cross_pkg", "other_pkg/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("nul_byte", "example_pkg/a\x00/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("win_drive", "C:/example_pkg/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("abs_file_part", "example_pkg:/etc/manifest.json", dist=_TempDist()),
                    _FakeEntryPoint("code_obj", "example_pkg:PluginClass", dist=_TempDist()),
                ],
            })
            with patch.object(metadata, "entry_points", return_value=fake_eps):
                addons = discover_addons()
                self.assertEqual(len(addons), 9)
                self.assertIn(
                    EntryPointInfo("example.sample", "example_pkg/manifest.json", ADDON_ENTRY_POINT_GROUP, "example-pkg"),
                    addons,
                )
                refs = discover_addon_manifests()
                self.assertEqual(
                    refs,
                    (AddonManifestRef("example.sample", "example_pkg/manifest.json", "example-pkg", manifest_path.resolve()),),
                )

    def test_rejects_c1_del_control_chars_and_whitespace_provider_fields(self) -> None:
        bad_name = _sample_manifest().to_dict()
        bad_name["name"] = "Bad\x7fName"
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(bad_name))
        bad_name["name"] = "Bad\x9bName"
        with self.assertRaises(ManifestError):
            validate_addon_manifest(json.dumps(bad_name))

        for bad_override in (
            {"display_name": "   "},
            {"row_separator": " "},
            {"row_prefix": "   "},
        ):
            with self.assertRaises(ManifestError):
                validate_message_provider({**EXAMPLE_PROVIDER, **bad_override})


if __name__ == "__main__":
    unittest.main()

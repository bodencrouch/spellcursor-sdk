# Spellcursor SDK

`spellcursor-sdk` is a zero-dependency Python 3.11+ protocol specification and development kit for building independent UI kinematics, accessibility, and declarative addon extensions compatible with Spellcursor and compatible hosts.

## Scope & Intended Uses

- **Declarative Addon Manifests & Capability Contracts** (`spellcursor_sdk.manifest`): Canonical schema validator (`AddonManifest`, `AddonAction`, `validate_addon_manifest`), `BUILTIN_ACTION_IDS` workflow allowlist, `OPERATION_CAPABILITIES` / `describe_workflow()`, `validate_message_provider()`, and `1.x` protocol compatibility helpers (`is_compatible_api_version()`). Executes no addon code and writes no files.
- **Entry-Point Discovery** (`spellcursor_sdk.registry`): Metadata-only inspection over Python `importlib.metadata` entry points (`spellcursor.addons`, `spellcursor.planners`). `discover_addon_manifests()` resolves packaged `manifest.json` data files without importing any Python module; `load_planner()` performs explicit opt-in loading with `allowed_distributions` allowlist enforcement.
- **Open Trajectory Protocol** (`spellcursor_sdk.trajectory`): Pure-Python coordinate/timing contracts (`MotionRequest`, `Trajectory`, `TrajectoryPlanner`, `MotionSession`, `ReferencePlanner`). Performs no device access, OS input injection, or network I/O. Intended for UI animation previews, HCI kinematics modeling, assistive ergonomics, and deterministic QA tooling.
- **Contract Testing** (`spellcursor_sdk.testing`): `assert_valid_planner()` helper for verifying `TrajectoryPlanner` invariants.

## Install

```sh
pip install git+https://github.com/bodencrouch/spellcursor-sdk.git
```

## Entry-Point Groups

Packages can ship declarative JSON addons (discovered and loaded without executing package Python code) via the `spellcursor.addons` group by pointing to the packaged `manifest.json` inside the distribution:

```toml
[project.entry-points."spellcursor.addons"]
my_addon = "my_package/manifest.json"
```

Compatible host actions in `workflow` must come from `BUILTIN_ACTION_IDS`, and optional declarative `message_provider` blocks must declare their provider key in `supported_apps`.

For standalone trajectory libraries, third-party packages can expose planners via:

```toml
[project.entry-points."spellcursor.planners"]
my_planner = "my_package:MyPlanner"
```

Discovery (`discover_planners()`) inspects installed metadata without importing or executing plugin code until a caller explicitly invokes `load_planner(name, allowed_distributions=...)`.

## Non-Affiliation & Non-Endorsement

`spellcursor-sdk` is an independent open-source protocol specification. It does not host, endorse, or control third-party extensions, and is not intended or supported for bypassing CAPTCHAs, Cloudflare/WAF challenges, bot-mitigation, anti-cheat systems, or access controls.

## Legal, Privacy & Security

- License: [MIT](LICENSE)
- Terms of Use: [TERMS.md](TERMS.md)
- Privacy Policy: [PRIVACY.md](PRIVACY.md)
- Security Policy: [SECURITY.md](SECURITY.md)

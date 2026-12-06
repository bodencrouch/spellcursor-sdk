# Spellcursor SDK

`spellcursor-sdk` is a zero-dependency Python 3.11+ protocol specification and development kit for building independent UI kinematics, accessibility, and declarative addon extensions compatible with Spellcursor and compatible hosts.

## Scope & Intended Uses

- **Open Trajectory Protocol** (`spellcursor_sdk.trajectory`): Pure-Python coordinate/timing contracts (`MotionRequest`, `Trajectory`, `TrajectoryPlanner`, `MotionSession`, `ReferencePlanner`). Performs no device access, OS input injection, or network I/O. Intended for UI animation previews, HCI kinematics modeling, assistive ergonomics, and deterministic QA tooling.
- **Declarative Addon Manifests** (`spellcursor_sdk.manifest`): Pure JSON validation (`AddonManifest`, `AddonAction`, `validate_addon_manifest`). Executes no addon code and writes no files.
- **Entry-Point Discovery** (`spellcursor_sdk.registry`): Metadata-only inspection over Python `importlib.metadata` entry points (`spellcursor.planners`, `spellcursor.addons`) with explicit opt-in loading and `allowed_distributions` allowlist enforcement.
- **Contract Testing** (`spellcursor_sdk.testing`): `assert_valid_planner()` helper for verifying `TrajectoryPlanner` invariants.

## Install

```sh
pip install -e .
```

## Entry-Point Groups

Third-party packages can expose planners or addon declarations via `pyproject.toml`:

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

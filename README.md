# Spellcursor SDK

`spellcursor-sdk` is a zero-dependency Python 3.11+ protocol specification and development kit for building independent extensions compatible with Spellcursor.

## Scope

- **Open Trajectory Protocol** (`spellcursor_sdk.trajectory`): Pure-Python coordinate/timing contracts (`MotionRequest`, `Trajectory`, `TrajectoryPlanner`, `MotionSession`, `ReferencePlanner`). Performs no device access or input injection.
- **Declarative Addon Manifests** (`spellcursor_sdk.manifest`): Pure JSON validation (`AddonManifest`, `AddonAction`, `validate_addon_manifest`). Executes no addon code and writes no files.
- **Entry-Point Discovery** (`spellcursor_sdk.registry`): Opt-in discovery over Python `importlib.metadata` entry points (`spellcursor.planners`, `spellcursor.addons`).
- **Contract Testing** (`spellcursor_sdk.testing`): `assert_valid_planner()` helper for verifying third-party `TrajectoryPlanner` implementations.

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

Discovery (`discover_planners()`) inspects installed metadata without importing or executing plugin code until a caller explicitly invokes `load_planner(name)`.

## Legal & Privacy

- License: [MIT](LICENSE)
- Terms of Use: [TERMS.md](TERMS.md)
- Privacy Policy: [PRIVACY.md](PRIVACY.md)

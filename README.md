# Spellcursor SDK

`spellcursor-sdk` is a zero-dependency Python 3.11+ protocol specification and development kit for building independent declarative JSON addons and accessibility message-provider declarations compatible with Spellcursor.

## Scope & Intended Uses

- **Declarative Addon Manifests & Capability Contracts** (`spellcursor_sdk.manifest`): Canonical JSON schema validator (`AddonManifest`, `AddonAction`, `validate_addon_manifest`), `BUILTIN_ACTION_IDS` workflow allowlist, `OPERATION_CAPABILITIES` / `describe_workflow()`, `validate_message_provider()`, and `1.x` protocol compatibility helpers (`is_compatible_api_version()`). Executes no addon code and writes no files.
- **Zero-Execution Entry-Point Discovery** (`spellcursor_sdk.registry`): Metadata-only inspection over Python `importlib.metadata` entry points (`spellcursor.addons`). `discover_addon_manifests()` resolves packaged `manifest.json` data files inside installed distributions without importing any third-party Python module.

## Install

```sh
pip install git+https://github.com/bodencrouch/spellcursor-sdk.git
```

## Entry-Point Group

Packages can ship declarative JSON addons (discovered and loaded without executing package Python code) via the `spellcursor.addons` group by pointing to the packaged `manifest.json` inside the distribution:

```toml
[project.entry-points."spellcursor.addons"]
my_addon = "my_package/manifest.json"
```

Compatible host actions in `workflow` must come from `BUILTIN_ACTION_IDS`, and optional declarative `message_provider` blocks must declare their provider key in `supported_apps`.

## Non-Affiliation & Non-Endorsement

`spellcursor-sdk` is an independent open-source protocol specification. It does not host, endorse, or control third-party extensions, and is not intended or supported for bypassing CAPTCHAs, Cloudflare/WAF challenges, bot-mitigation, anti-cheat systems, or access controls.

## Legal, Privacy & Security

- License: [MIT](LICENSE)
- Terms of Use: [TERMS.md](TERMS.md)
- Privacy Policy: [PRIVACY.md](PRIVACY.md)
- Security Policy: [SECURITY.md](SECURITY.md)

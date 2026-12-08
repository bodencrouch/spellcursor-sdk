# Security Policy — Spellcursor SDK

## Supported Versions

Security updates target the current development release line (`0.3.x`).

| Version | Supported |
| ------- | --------- |
| 0.3.x   | Yes       |

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately via GitHub Security Advisories:

- [Report a vulnerability](https://github.com/bodencrouch/spellcursor-sdk/security/advisories/new)

Do **not** open public issues for undisclosed security vulnerabilities.

## Security Boundaries

1. **Zero-Execution Discovery:** `discover_addons()` and `discover_addon_manifests()` inspect `importlib.metadata` entry points and resolve packaged `manifest.json` data files without importing or executing any third-party Python module. Path traversal (`..`), absolute paths, and symlinks are rejected.
2. **Declarative JSON Validation:** `validate_addon_manifest()` and `validate_message_provider()` reject duplicate JSON keys, enforce `MAX_MANIFEST_BYTES` and `BUILTIN_ACTION_IDS`, block reserved `spellcursor.*` namespaces by default, and never execute code.

## Out-of-Scope Requests

Reports, issues, or pull requests seeking to adapt the protocol for bypassing CAPTCHAs, WAFs, bot-mitigation, anti-cheat protections, or authentication gates are out of scope and will not be supported.

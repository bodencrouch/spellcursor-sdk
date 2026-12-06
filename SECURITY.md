# Security Policy — Spellcursor SDK

## Supported Versions

Security updates target the current development release line (`0.1.x`).

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately via GitHub Security Advisories:

- [Report a vulnerability](https://github.com/bodencrouch/spellcursor-sdk/security/advisories/new)

Do **not** open public issues for undisclosed security vulnerabilities.

## Security Boundaries

1. **Metadata-Only Discovery vs. Explicit Loading:** `discover_planners()` and `discover_addons()` inspect `importlib.metadata` entry points without importing or executing plugin code. Calling `load_planner()` imports and instantiates the selected Python entry point in the caller's process without sandboxing.
2. **Distribution Allowlisting:** Callers should restrict dynamically loaded planners in security-sensitive contexts by passing `allowed_distributions=(...)` to `load_planner()`, which verifies `ep.dist.name` before calling `ep.load()`.
3. **Declarative JSON Validation:** `validate_addon_manifest()` rejects duplicate JSON keys, enforces `MAX_MANIFEST_BYTES`, and never executes code.

## Out-of-Scope Requests

Reports, issues, or pull requests seeking to adapt the protocol for bypassing CAPTCHAs, WAFs, bot-mitigation, anti-cheat protections, or authentication gates are out of scope and will not be supported.

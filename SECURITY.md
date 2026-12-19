# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `0.5.x` | Yes |
| `< 0.5.0` | No |

## Reporting a Vulnerability

Please report security issues privately through GitHub's **Security Advisories** tab on this repository (`https://github.com/iridyne/replica/security/advisories/new`).

Do not open a public issue for unpatched vulnerabilities. Include steps to reproduce, the affected version, and expected impact.

## Security Model Notes

- Replica runs locally with Python 3.12+ standard library only and zero runtime dependencies.
- `privacy.toml` matching is fail-closed for outbound checks and `PostToolUse` hook gating.
- `.replica/llm.toml` stores only `api_key_env` variable names and rejects plaintext `api_key` values.

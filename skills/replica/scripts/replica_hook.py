#!/usr/bin/env python3
"""Claude Code PostToolUse deterministic outbound gate hook (zero external dependencies).

Runs automatically after Write|Edit ONLY on outbound draft/prose files when a `.replica/`
bundle exists in the workspace:
- Ignores source code (.py, .ts, .rs, .go, etc.) and repo docs so normal coding is never interrupted.
- Hard-blocks privacy.toml leaks fail-closed (exit 2 + redacted JSON block reason).
- Returns compact line-level repair feedback via PostToolUse additionalContext for AI-slop / defects.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_CANDIDATE_SRCS = (
    _SCRIPT_DIR.parents[2] / "src",
    _SCRIPT_DIR / "src",
)
for _src in _CANDIDATE_SRCS:
    if (_src / "replica").is_dir():
        sys.path.insert(0, str(_src))
        break

from replica.information import detect_unanchored_claims  # noqa: E402
from replica.linter import (  # noqa: E402
    LAYER0_RULE_IDS,
    lint_text,
    load_linter_config,
    load_personal_lexicon,
    load_privacy_config,
)
from replica.packer import SCENE_TO_REGISTER, find_replica_bundle  # noqa: E402

_OUTBOUND_NAME_RE = re.compile(
    r"(?:^|/)(?:email|draft|reply|message|outreach|resume|cv|pitch|post|speech|cover[-_]?letter|sms|wechat|tg[-_])[^/]*\.(?:md|txt|typ)$",
    re.IGNORECASE,
)


def _infer_scene(path_str: str) -> tuple[str, bool]:
    low = path_str.lower()
    if "resume" in low or "/cv" in low or low.startswith("cv"):
        return "resume", True
    if "outreach" in low or "cover" in low or "pitch" in low:
        return "outreach", True
    if "sms" in low or "reply" in low or "message" in low or "wechat" in low or "tg-" in low or "tg_" in low:
        return "sms", True
    if "speech" in low or "talk" in low:
        return "speech", False
    if "email" in low or "draft" in low:
        return "email", True
    return "general", False


def _strip_frontmatter_or_email_header(text: str) -> str:
    lines = text.splitlines()
    for idx, line in enumerate(lines[:10]):
        if line.strip() == "---" and any(
            re.match(r"^(?:收件人|主题|发件人|To|Subject|From)[：:]", prev.strip())
            for prev in lines[:idx]
        ):
            return "\n".join(lines[idx + 1 :])
    return text


def evaluate_hook_payload(payload: dict) -> tuple[int, dict | None]:
    """Evaluate a Claude Code PostToolUse JSON payload and return (exit_code, optional_json_stdout)."""
    tool_input = payload.get("tool_input") or {}
    file_path_raw = tool_input.get("file_path") or tool_input.get("path") or ""
    if not isinstance(file_path_raw, str) or not file_path_raw.strip():
        return 0, None

    normalized = file_path_raw.replace("\\", "/")
    if not _OUTBOUND_NAME_RE.search(normalized):
        return 0, None

    target = Path(file_path_raw)
    if not target.is_file():
        return 0, None

    cwd_raw = payload.get("cwd")
    start_dir = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else target.parent
    try:
        bundle_dir = find_replica_bundle(start_dir)
    except FileNotFoundError:
        try:
            bundle_dir = find_replica_bundle(target.parent)
        except FileNotFoundError:
            return 0, None

    cfg = load_linter_config(bundle_dir / "replica.toml") if (bundle_dir / "replica.toml").exists() else None
    priv = load_privacy_config(bundle_dir / "privacy.toml") if (bundle_dir / "privacy.toml").exists() else None
    lex = load_personal_lexicon(bundle_dir / "lexicon.json") if (bundle_dir / "lexicon.json").exists() else None

    scene, plain_text = _infer_scene(normalized)
    if normalized.lower().endswith(".typ"):
        plain_text = False
    register = SCENE_TO_REGISTER.get(scene, scene)
    raw_text = target.read_text(encoding="utf-8", errors="replace")
    body = _strip_frontmatter_or_email_header(raw_text)

    res = lint_text(
        body,
        plain_text=plain_text,
        register=register,
        l1_limits=cfg["l1_limits"] if (cfg and cfg["register"] == register) else None,
        extra_banned=cfg["extra_banned"] if cfg else None,
        disabled_rules=cfg["disabled_rules"] if cfg else None,
        privacy_terms=priv["blocked_terms"] if priv else None,
        privacy_patterns=priv["blocked_patterns"] if priv else None,
        personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
    )

    privacy_hits = [d for d in res["defects"] if d["rule_id"] == "privacy-leak"]
    if privacy_hits:
        reason = (
            f"Replica privacy gate BLOCKED {target.name}: {len(privacy_hits)} restricted privacy.toml match(es) detected "
            f"(lines {[h['line'] for h in privacy_hits]}, content redacted). Remove confidential terms before continuing."
        )
        return 2, {"decision": "block", "reason": reason}

    structural = [s for s in res["suggestions"] if s["rule_id"] != "l1-punctuation-drift"]
    structural.sort(key=lambda item: (0 if item["rule_id"] in LAYER0_RULE_IDS else 1, item["line"]))
    findings = res["defects"] + structural
    unanchored = detect_unanchored_claims(body) if scene in ("outreach", "resume") else []
    if not findings and not unanchored:
        return 0, None

    summary_lines = [
        f"Replica outbound hook flagged {len(findings) + len(unanchored)} issue(s) in {target.name} (scene={scene}):"
    ]
    for item in findings[:8]:
        tag = "LAYER0" if item["rule_id"] in LAYER0_RULE_IDS else item["tier"].upper()
        summary_lines.append(
            f"- [{tag}] L{item['line']} {item['rule_id']}: {item['message']} | {item['quote']}"
        )
    for item in unanchored[:4]:
        summary_lines.append(
            f"- [UNANCHORED] {item['reason']} | {item['sentence'][:90]}"
        )
    summary_lines.append("Run check --review. Fix required items; keep justified style choices. Never add facts to silence a warning.")
    return 0, {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": "\n".join(summary_lines),
        }
    }


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0

    code, out = evaluate_hook_payload(payload)
    if out is not None:
        print(json.dumps(out, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

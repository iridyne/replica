"""Command-line entrypoint for replica (stdlib-only)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .linter import lint_text, verify_edit
from .observer import VALID_BUCKETS, record_final, record_original, summarize_ledger
from .stylometry import format_markdown_report, parse_corpus_file, profile_texts


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="replica", description="Voice distillation & anti-slop toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prof = sub.add_parser("profile", help="Compute L1 stylometric profile for a corpus or document.")
    p_prof.add_argument("path", type=Path)
    p_prof.add_argument("--json", action="store_true", dest="as_json")

    p_lint = sub.add_parser("lint", help="Run Stage-2 Defect & Suggestion lint checks.")
    p_lint.add_argument("path", type=Path)
    p_lint.add_argument("--plain-text", action="store_true", help="Enforce zero Markdown tokens in plain text.")
    p_lint.add_argument("--strict", action="store_true", help="Exit 1 on Track B suggestions as well as defects.")
    p_lint.add_argument("--json", action="store_true", dest="as_json")

    p_ver = sub.add_parser("verify-edit", help="Check factual parity and second-order slop regressions.")
    p_ver.add_argument("before", type=Path)
    p_ver.add_argument("after", type=Path)
    p_ver.add_argument("--json", action="store_true", dest="as_json")

    p_obs = sub.add_parser("observe", help="Log and inspect original -> final human edit pairs.")
    obs_sub = p_obs.add_subparsers(dest="obs_cmd", required=True)

    p_orig = obs_sub.add_parser("record-original", help="Record an unedited draft.")
    p_orig.add_argument("path", type=Path)
    p_orig.add_argument("--ledger", type=Path, required=True)
    p_orig.add_argument("--register", required=True)
    p_orig.add_argument("--label", default="")

    p_fin = obs_sub.add_parser("record-final", help="Record final human-edited text for an entry ID.")
    p_fin.add_argument("path", type=Path)
    p_fin.add_argument("--ledger", type=Path, required=True)
    p_fin.add_argument("--id", required=True, dest="entry_id")
    p_fin.add_argument("--bucket", choices=VALID_BUCKETS, default="voice")
    p_fin.add_argument("--note", default="")

    p_sum = obs_sub.add_parser("summary", help="Summarize edit ledger statistics.")
    p_sum.add_argument("--ledger", type=Path, required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "profile":
        texts = parse_corpus_file(args.path)
        prof = profile_texts(texts)
        if args.as_json:
            print(json.dumps(prof, ensure_ascii=False, indent=2))
        else:
            print(format_markdown_report(prof, args.path.name))
        return 0

    if args.command == "lint":
        text = args.path.read_text(encoding="utf-8")
        res = lint_text(text, plain_text=args.plain_text)
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            for item in res["defects"] + res["suggestions"]:
                print(f"[{item['tier'].upper()}] L{item['line']} {item['rule_id']}: {item['message']} | {item['quote']}")
            print(f"Summary: defects={len(res['defects'])}, suggestions={len(res['suggestions'])}")
        has_err = bool(res["defects"]) or (args.strict and bool(res["suggestions"]))
        return 1 if has_err else 0

    if args.command == "verify-edit":
        res = verify_edit(args.before.read_text(encoding="utf-8"), args.after.read_text(encoding="utf-8"))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.command == "observe":
        if args.obs_cmd == "record-original":
            rec = record_original(
                args.ledger,
                args.path.read_text(encoding="utf-8"),
                register=args.register,
                label=args.label,
            )
            print(json.dumps({"entry_id": rec["entry_id"], "content_hash": rec["content_hash"], "char_len": rec["char_len"]}))
            return 0
        if args.obs_cmd == "record-final":
            rec = record_final(
                args.ledger,
                args.entry_id,
                args.path.read_text(encoding="utf-8"),
                bucket=args.bucket,
                note=args.note,
            )
            print(json.dumps({"entry_id": rec["entry_id"], "no_change": rec["no_change"], "char_delta": rec["char_delta"]}))
            return 0
        if args.obs_cmd == "summary":
            print(json.dumps(summarize_ledger(args.ledger), ensure_ascii=False, indent=2))
            return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

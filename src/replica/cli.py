"""Command-line entrypoint for replica (stdlib-only)."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .compiler import compile_voice_kit
from .linter import REGISTER_L1_LIMITS, lint_text, load_linter_config, verify_edit
from .observer import VALID_BUCKETS, record_final, record_original, summarize_ledger
from .stylometry import format_markdown_report, parse_corpus_file, profile_texts


def _resolve_examples_dir() -> Path:
    for candidate in (Path.cwd() / "examples", Path(__file__).resolve().parents[2] / "examples"):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("Could not locate 'examples/' fixture directory.")


def _run_demo() -> int:
    examples = _resolve_examples_dir()
    demo_corpus = examples / "demo_corpus"
    clean_text = (examples / "sample_clean_zh.txt").read_text(encoding="utf-8")
    slop_text = (examples / "sample_slop_zh.md").read_text(encoding="utf-8")
    before_text = (examples / "sample_before.txt").read_text(encoding="utf-8")
    after_text = (examples / "sample_after.txt").read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        kit_dir = tmp / "kit"

        print("=== 0. Stage-0 Compiler (replica init over examples/demo_corpus) ===")
        init_res = compile_voice_kit(demo_corpus, kit_dir, register="general", max_shots=3)
        cfg = load_linter_config(kit_dir / "replica.toml")
        print(
            f"docs={init_res['doc_count']} | counts={init_res['register_counts']} | "
            f"exemplars={init_res['selected_exemplars']} | skew_warning={init_res['skew_warning']} | "
            f"l1_limits={cfg['l1_limits']}"
        )

        print("\n=== 1. Stage-1 Stylometric Profile (examples/sample_clean_zh.txt) ===")
        prof = profile_texts([clean_text])
        print(
            f"chars={prof['non_ws_chars']} | sentences={prof['sentence_count']} | "
            f"median_sent={prof['sentence_len_median']} | median_clause={prof['clause_len_median']} | "
            f"commas={prof['punctuation_per_1k']['，']}/1k | periods={prof['punctuation_per_1k']['。']}/1k"
        )

        print("\n=== 2. Stage-2 Config-Driven Lint (--config replica.toml) ===")
        slop_res = lint_text(
            slop_text,
            plain_text=True,
            register=cfg["register"],
            l1_limits=cfg["l1_limits"],
            extra_banned=cfg["extra_banned"],
            disabled_rules=cfg["disabled_rules"],
        )
        for item in slop_res["defects"] + slop_res["suggestions"]:
            print(f"  [{item['tier'].upper()}] L{item['line']} {item['rule_id']}: {item['quote']}")
        print(f"Slop summary: defects={len(slop_res['defects'])}, suggestions={len(slop_res['suggestions'])}")

        clean_res = lint_text(
            clean_text,
            plain_text=True,
            register=cfg["register"],
            l1_limits=cfg["l1_limits"],
            extra_banned=cfg["extra_banned"],
            disabled_rules=cfg["disabled_rules"],
        )
        print(f"Clean summary: defects={len(clean_res['defects'])}, suggestions={len(clean_res['suggestions'])}")

        print("\n=== 3. Post-Edit Fact Gate (verify-edit) ===")
        good_edit = verify_edit(before_text, after_text)
        bad_edit = verify_edit(
            before_text,
            "这不是一次普通升级，而是系统稳定运行。\n我们在提交前补充了静态校验。",
        )
        print(f"Valid edit ok={good_edit['ok']} | dropped={good_edit['dropped']} | fabricated={good_edit['fabricated']}")
        print(
            f"Bad edit ok={bad_edit['ok']} | dropped={bad_edit['dropped']} | "
            f"second_order_slop={bad_edit['second_order_slop']}"
        )

        print("\n=== 4. Observer Diff Loop (Temp JSONL Ledger, Zero Repo Writes) ===")
        ledger = tmp / "demo_edits.jsonl"
        orig = record_original(ledger, before_text, register="general", label="demo")
        final = record_final(ledger, orig["entry_id"], after_text, bucket="slop", note="demo cleanup")
        summary = summarize_ledger(ledger)
        print(
            f"entry_id={orig['entry_id']} | char_delta={final['char_delta']} | "
            f"no_change={final['no_change']} | ledger_summary={json.dumps(summary, ensure_ascii=False)}"
        )

    ok = (
        init_res["selected_exemplars"] >= 2
        and bool(slop_res["defects"])
        and bool(slop_res["suggestions"])
        and not clean_res["defects"]
        and not clean_res["suggestions"]
        and good_edit["ok"]
        and not bad_edit["ok"]
        and summary["finals"] == 1
    )
    print(f"\nDEMO_STATUS: {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="replica", description="Voice distillation & anti-slop toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Compile a personal corpus into replica.toml and voice-card.md.")
    p_init.add_argument("source", type=Path, help="Corpus file (.md/.txt/.html/.jsonl) or directory.")
    p_init.add_argument("--out", type=Path, required=True, help="Output directory for replica.toml and voice-card.md.")
    p_init.add_argument(
        "--register",
        choices=tuple(REGISTER_L1_LIMITS.keys()),
        default="general",
        help="Target writing register (default: general).",
    )
    p_init.add_argument("--shots", type=int, default=4, help="Maximum positive exemplars to select (default: 4).")
    p_init.add_argument("--name", default="", dest="author_label", help="Optional author/profile label.")
    p_init.add_argument("--json", action="store_true", dest="as_json")

    p_prof = sub.add_parser("profile", help="Compute L1 stylometric profile for a corpus or document.")
    p_prof.add_argument("path", type=Path)
    p_prof.add_argument("--json", action="store_true", dest="as_json")

    p_lint = sub.add_parser("lint", help="Run Stage-2 Defect & Suggestion lint checks.")
    p_lint.add_argument("path", type=Path)
    p_lint.add_argument("--plain-text", action="store_true", help="Enforce zero Markdown tokens in plain text.")
    p_lint.add_argument("--config", type=Path, help="Path to replica.toml generated by `replica init`.")
    p_lint.add_argument(
        "--register",
        choices=tuple(REGISTER_L1_LIMITS.keys()),
        default=None,
        help="Register preset controlling L1 punctuation thresholds (overrides config register).",
    )
    p_lint.add_argument("--strict", action="store_true", help="Exit 1 on Track B suggestions as well as defects.")
    p_lint.add_argument("--json", action="store_true", dest="as_json")

    sub.add_parser("demo", help="Run a zero-side-effect end-to-end showcase over examples/ fixtures.")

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

    if args.command == "init":
        summary = compile_voice_kit(
            args.source,
            args.out,
            register=args.register,
            max_shots=args.shots,
            author_label=args.author_label,
        )
        if args.as_json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(f"Generated config: {summary['config_path']}")
            print(f"Generated voice card: {summary['voice_card_path']}")
            print(
                f"Indexed {summary['doc_count']} docs ({summary['register_counts']}) | "
                f"selected {summary['selected_exemplars']} exemplars | register={summary['register']}"
            )
            if summary["skew_warning"]:
                print("WARNING: >80% of indexed docs are informal notes while target register is 'email'.")
        return 0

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
        cfg = load_linter_config(args.config) if args.config else None
        register = args.register or (cfg["register"] if cfg else "general")
        res = lint_text(
            text,
            plain_text=args.plain_text,
            register=register,
            l1_limits=cfg["l1_limits"] if cfg else None,
            extra_banned=cfg["extra_banned"] if cfg else None,
            disabled_rules=cfg["disabled_rules"] if cfg else None,
        )
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            for item in res["defects"] + res["suggestions"]:
                print(f"[{item['tier'].upper()}] L{item['line']} {item['rule_id']}: {item['message']} | {item['quote']}")
            print(f"Summary: defects={len(res['defects'])}, suggestions={len(res['suggestions'])}")
        has_err = bool(res["defects"]) or (args.strict and bool(res["suggestions"]))
        return 1 if has_err else 0

    if args.command == "demo":
        return _run_demo()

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

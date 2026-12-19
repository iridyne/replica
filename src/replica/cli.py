"""Command-line entrypoint for replica (stdlib-only)."""

from __future__ import annotations

import argparse
import difflib
import json
import sys
import tempfile
from pathlib import Path

from .arena import format_arena_markdown, run_arena, score_blind_votes
from .revision import apply_edits
from .awareness import diagnose_bundle_readiness, format_status_markdown
from .compiler import compile_voice_kit, ingest_gold_exemplar, render_distill_prompt
from .critique import (
    VALID_CRITIQUE_CATEGORIES,
    VALID_CRITIQUE_SCENES,
    add_critique,
    format_critiques_markdown,
    load_critiques,
    render_critic_prompt,
)
from .evaluator import evaluate_benchmark, evaluate_corpus_dir, format_eval_report
from .induce import (
    apply_principles_to_bundle,
    evaluate_induced_principles,
    format_induction_report_markdown,
    induce_principles,
    load_bundle_principles,
    render_human_ballot_markdown,
)
from .information import (
    compare_before_after_taste,
    format_taste_score_markdown,
    score_information_taste,
)
from .learner import (
    analyze_edit_pairs,
    format_learn_report,
    format_session_learn_report,
    load_pairs_from_dir,
    load_pairs_from_git,
    load_pairs_from_ledger,
    mine_session_corrections,
)
from .linter import (
    REGISTER_L1_LIMITS,
    check_privacy,
    lint_text,
    load_linter_config,
    load_personal_lexicon,
    load_privacy_config,
    review_findings,
    verify_edit,
)
from .indicators import attach_indicators, format_indicators
from .llm import VALID_PROVIDERS, run_byok_pipeline
from .normative import (
    build_blind_judge_prompts,
    build_split_cohort_pointwise_prompts,
    compare_revision,
    evaluate_matched_pairs,
    format_normative_benchmark_markdown,
    format_revision_audit_markdown,
    score_normative_goodness,
)
from .observer import VALID_BUCKETS, record_final, record_original, summarize_ledger
from .packer import SCENE_TO_REGISTER, VALID_SCENES, find_replica_bundle, pack_scene
from .stylometry import format_markdown_report, parse_corpus_file, profile_texts


def _resolve_examples_dir() -> Path:
    for candidate in (Path.cwd() / "examples", Path(__file__).resolve().parents[2] / "examples"):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("Could not locate 'examples/' fixture directory.")


def _resolve_normative_pairs() -> Path:
    for candidate in (
        Path.cwd() / "benchmarks" / "normative_matched_20.json",
        Path(__file__).resolve().parents[2] / "benchmarks" / "normative_matched_20.json",
    ):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate 'benchmarks/normative_matched_20.json'.")


def _resolve_benchmarks_manifest() -> Path:
    for candidate in (
        Path.cwd() / "benchmarks" / "manifest.toml",
        Path(__file__).resolve().parents[2] / "benchmarks" / "manifest.toml",
    ):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate 'benchmarks/manifest.toml'.")


def _run_demo() -> int:
    examples = _resolve_examples_dir()
    demo_corpus = examples / "demo_corpus"
    demo_replica = examples / "demo_replica"
    demo_pairs = examples / "demo_pairs"
    clean_text = (examples / "sample_clean_zh.txt").read_text(encoding="utf-8")
    slop_text = (examples / "sample_slop_zh.md").read_text(encoding="utf-8")
    before_text = (examples / "sample_before.txt").read_text(encoding="utf-8")
    after_text = (examples / "sample_after.txt").read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        kit_dir = tmp / "kit"

        print("=== 0. Layer-1 Bundle Compiler (init --bundle over examples/demo_corpus) ===")
        init_res = compile_voice_kit(demo_corpus, kit_dir, register="general", max_shots=3, bundle=True)
        cfg = load_linter_config(kit_dir / "replica.toml")
        print(
            f"docs={init_res['doc_count']} | exemplars={init_res['selected_exemplars']} | "
            f"bundle_files={len(init_res['bundle_files'])} | skew_warning={init_res['skew_warning']}"
        )

        print("\n=== 1. Layer-1 Stylometric Profile (examples/sample_clean_zh.txt) ===")
        prof = profile_texts([clean_text])
        print(
            f"chars={prof['non_ws_chars']} | median_sent={prof['sentence_len_median']} | "
            f"median_clause={prof['clause_len_median']} | commas={prof['punctuation_per_1k']['，']}/1k"
        )

        print("\n=== 2. Layer-2 Scene Packs (outreach + sms with private-section stripping) ===")
        outreach_pack = pack_scene(demo_replica, scene="outreach", to="Alex", topic="Cache")
        sms_pack = pack_scene(demo_replica, scene="sms", to="Alex")
        print(
            f"outreach_casualness={outreach_pack['casualness']} | outreach_tiers={outreach_pack['allowed_exemplar_tiers']} | "
            f"stripped_private={outreach_pack['stripped_private_sections']} | sms_recipient={sms_pack['matched_recipient']}"
        )

        print("\n=== 3. Layer-3 Config + Privacy Gate (lint --config --privacy) ===")
        demo_cfg = load_linter_config(demo_replica / "replica.toml")
        demo_priv = load_privacy_config(demo_replica / "privacy.toml")
        slop_res = lint_text(
            slop_text,
            plain_text=True,
            register=demo_cfg["register"],
            l1_limits=demo_cfg["l1_limits"],
            extra_banned=demo_cfg["extra_banned"],
            disabled_rules=demo_cfg["disabled_rules"],
        )
        leak_res = lint_text(
            "下周二把 Project-Helios 的压测报告发你。",
            plain_text=True,
            register="sms",
            privacy_terms=demo_priv["blocked_terms"],
            privacy_patterns=demo_priv["blocked_patterns"],
        )
        clean_res = lint_text(
            clean_text,
            plain_text=True,
            register=demo_cfg["register"],
            l1_limits=demo_cfg["l1_limits"],
            extra_banned=demo_cfg["extra_banned"],
            disabled_rules=demo_cfg["disabled_rules"],
            privacy_terms=demo_priv["blocked_terms"],
            privacy_patterns=demo_priv["blocked_patterns"],
        )
        print(f"Slop findings: defects={len(slop_res['defects'])}, suggestions={len(slop_res['suggestions'])}")
        print(f"Privacy leak block: {[f['rule_id'] + ':' + f['quote'] for f in leak_res['defects']]}")
        print(f"Clean check: defects={len(clean_res['defects'])}, suggestions={len(clean_res['suggestions'])}")

        print("\n=== 4. Post-Edit Parity + Layer-4 Diff Learner (verify-edit + learn) ===")
        good_edit = verify_edit(before_text, after_text)
        bad_edit = verify_edit(before_text, "这不是一次普通升级，而是系统稳定运行。\n我们在提交前补充了静态校验。")
        pairs = load_pairs_from_dir(demo_pairs)
        learned = analyze_edit_pairs(pairs)
        print(f"Valid edit ok={good_edit['ok']} | Bad edit ok={bad_edit['ok']}")
        print(
            f"Learned from {learned['pair_count']} pairs | avg_char_delta={learned['avg_char_delta']} | "
            f"candidate_extra_banned={learned['candidate_extra_banned']}"
        )

    ok = (
        init_res["selected_exemplars"] >= 2
        and len(init_res["bundle_files"]) == 4
        and outreach_pack["stripped_private_sections"] >= 1
        and outreach_pack["allowed_exemplar_tiers"] == [1, 2]
        and sms_pack["matched_recipient"]
        and any(f["rule_id"] == "privacy-leak" for f in leak_res["defects"])
        and bool(slop_res["defects"])
        and bool(slop_res["suggestions"])
        and not clean_res["defects"]
        and not clean_res["suggestions"]
        and good_edit["ok"]
        and not bad_edit["ok"]
        and learned["pair_count"] >= 3
        and bool(learned["candidate_extra_banned"])
    )
    print(f"\nDEMO_STATUS: {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="replica", description="Voice distillation & anti-slop toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Compile a personal corpus into replica.toml, voice-card.md, or a full .replica/ bundle.")
    p_init.add_argument("source", type=Path, help="Corpus file (.md/.txt/.html/.jsonl/.json/.eml/.mbox) or directory.")
    p_init.add_argument("--out", type=Path, required=True, help="Output directory for replica files.")
    p_init.add_argument(
        "--register",
        choices=tuple(REGISTER_L1_LIMITS.keys()),
        default="general",
        help="Target writing register (default: general).",
    )
    p_init.add_argument("--shots", type=int, default=4, help="Maximum positive exemplars to select (default: 4).")
    p_init.add_argument("--name", default="", dest="author_label", help="Optional author/profile label.")
    p_init.add_argument("--author-filter", default="", help="Optional sender/author filter for .mbox emails or chat export .json.")
    p_init.add_argument("--bundle", action="store_true", help="Also scaffold identity.md, privacy.toml, and memory/ files.")
    p_init.add_argument("--json", action="store_true", dest="as_json")

    p_qs = sub.add_parser("quickstart", help="One-command setup of a .replica/ bundle (uses examples/demo_corpus if omitted).")
    p_qs.add_argument("source", nargs="?", type=Path, default=None, help="Optional corpus folder or file.")
    p_qs.add_argument("--out", type=Path, default=Path(".replica"), help="Target bundle directory (default: .replica).")
    p_qs.add_argument("--register", choices=tuple(REGISTER_L1_LIMITS.keys()), default="general")
    p_qs.add_argument("--shots", type=int, default=4)
    p_qs.add_argument("--name", default="", dest="author_label")
    p_qs.add_argument("--author-filter", default="", help="Optional sender/author filter for .mbox emails or chat export .json.")
    p_qs.add_argument("--json", action="store_true", dest="as_json")

    p_ingest = sub.add_parser(
        "ingest",
        help="Incrementally promote one human-approved gold text into .replica/voice-card.md and lexicon.json.",
    )
    p_ingest.add_argument("path", nargs="?", type=Path, default=None, help="Source file path or '-' for stdin.")
    p_ingest.add_argument("--text", default=None, help="Inline gold text string.")
    p_ingest.add_argument("--stdin", action="store_true", help="Read gold text from stdin.")
    p_ingest.add_argument("--scene", choices=tuple(VALID_SCENES) + ("general", "notes"), default="outreach")
    p_ingest.add_argument("--label", default="", help="Short source/context tag (e.g. 'v2ex-outreach-gold').")
    p_ingest.add_argument("--tier", type=int, choices=(1, 2, 3), default=None, help="Optional trust tier override (1, 2, or 3).")
    p_ingest.add_argument("--force", action="store_true", help="Bypass Layer-0 / anti-slop quality gate when promoting an intentional specimen.")
    p_ingest.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
    p_ingest.add_argument("--json", action="store_true", dest="as_json")

    p_pack = sub.add_parser("pack", help="Compile a privacy-filtered scene packet from a .replica/ bundle.")
    p_pack.add_argument(
        "bundle_dir",
        nargs="?",
        type=Path,
        default=None,
        help="Optional .replica/ bundle directory (auto-discovers REPLICA_HOME, CWD parents, or ~/.replica if omitted).",
    )
    p_pack.add_argument("--scene", choices=VALID_SCENES, required=True, help="Target outbound scenario.")
    p_pack.add_argument("--to", default="", help="Optional recipient keyword matched in memory/people.md.")
    p_pack.add_argument("--topic", default="", help="Optional topic keywords matched in memory/projects.md.")
    p_pack.add_argument("--shots", type=int, default=3, help="Maximum voice exemplars to include.")
    p_pack.add_argument("--compact", action="store_true", help="Emit token-efficient high-density packet tailored for AI agents.")
    p_pack.add_argument("--allow-private", action="store_true", help="Include private sections (disabled by default).")
    p_pack.add_argument("--out", type=Path, default=None, help="Optional file path to write the scene packet Markdown.")
    p_pack.add_argument("--json", action="store_true", dest="as_json")

    def _add_byok_args(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument(
            "--scene",
            choices=tuple(VALID_SCENES) + ("general", "notes"),
            default="email",
            help="Target outbound scene/register (default: email).",
        )
        subparser.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
        subparser.add_argument("--to", default="", help="Optional recipient keyword matched in memory/people.md.")
        subparser.add_argument("--topic", default="", help="Optional topic keywords matched in memory/projects.md.")
        subparser.add_argument("--shots", type=int, default=3, help="Maximum voice exemplars to include (default: 3).")
        subparser.add_argument("--plain-text", action="store_true", help="Enforce zero Markdown tokens (default on for sms/email/outreach/resume).")
        subparser.add_argument("--markdown", action="store_true", help="Allow Markdown tokens even when --scene is sms/email/outreach/resume.")
        subparser.add_argument("--no-strict", action="store_true", help="Only auto-repair Track A defects/privacy/facts; ignore Track B suggestions.")
        subparser.add_argument("--max-retries", type=int, default=2, help="Maximum deterministic gate repair retries (default: 2).")
        subparser.add_argument("--provider", choices=VALID_PROVIDERS, default="auto", help="BYOK provider protocol: auto, openai (OpenAI/DeepSeek/OpenRouter/Ollama), or anthropic.")
        subparser.add_argument("--base-url", default=None, help="BYOK API base URL (or REPLICA_BASE_URL / llm.toml).")
        subparser.add_argument("--model", default=None, help="BYOK model ID (or REPLICA_MODEL / llm.toml).")
        subparser.add_argument("--api-key-env", default=None, help="Environment variable holding your BYOK API key.")
        subparser.add_argument("--temperature", type=float, default=None, help="Sampling temperature (default: 0.4).")
        subparser.add_argument("--max-tokens", type=int, default=None, help="Maximum output tokens (default: 1200).")
        subparser.add_argument("--timeout", type=int, default=None, help="HTTP request timeout in seconds (default: 60).")
        subparser.add_argument("--dry-run", action="store_true", help="Compile and print Stage-1 prompt + resolved BYOK config without calling the API.")
        subparser.add_argument("--out", type=Path, default=None, help="Optional output file path for the generated text.")
        subparser.add_argument("--json", action="store_true", dest="as_json")

    p_draft = sub.add_parser(
        "draft",
        help="Generate voice-aligned text with your BYOK LLM, gated by deterministic lint/privacy/fact auto-repair.",
    )
    p_draft.add_argument("prompt", nargs="?", default=None, help="Drafting instruction (or pass via --stdin / pipe).")
    p_draft.add_argument("--stdin", action="store_true", help="Read drafting instruction from stdin.")
    p_draft.add_argument("--before", type=Path, default=None, help="Optional reference facts file for verify-edit parity.")
    p_draft.add_argument("--before-text", default=None, help="Optional inline reference facts for verify-edit parity.")
    _add_byok_args(p_draft)

    p_rewrite = sub.add_parser(
        "rewrite",
        help="Rewrite an existing draft into your compiled voice using your BYOK LLM with strict numeric/URL parity.",
    )
    p_rewrite.add_argument("path", nargs="?", default=None, help="Source draft file path or '-' for stdin.")
    p_rewrite.add_argument("--text", default=None, help="Inline source text to rewrite.")
    p_rewrite.add_argument("--stdin", action="store_true", help="Read source text from stdin.")
    p_rewrite.add_argument("--instruction", default="", help="Optional extra guidance (e.g., shorter, more casual).")
    p_rewrite.add_argument('--minimal', action='store_true', help='Request exact edits with reasons; preserve untouched lines and report unsafe proposals.')
    _add_byok_args(p_rewrite)

    p_check = sub.add_parser("check", help="Atomic agent gate: run lint + auto-discovered privacy + optional verify-edit via stdin/text/file.")
    p_check.add_argument("path", nargs="?", default=None, help="Draft file path or '-' for stdin.")
    p_check.add_argument("--text", default=None, help="Inline draft text string (avoids temporary files).")
    p_check.add_argument("--stdin", action="store_true", help="Read draft text from stdin.")
    p_check.add_argument(
        "--scene",
        choices=tuple(VALID_SCENES) + ("general", "notes"),
        default="general",
        help="Target scene or register (default: general).",
    )
    p_check.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
    p_check.add_argument("--before", type=Path, default=None, help="Optional reference file for verify-edit fact parity.")
    p_check.add_argument("--before-text", default=None, help="Optional inline reference text for verify-edit fact parity.")
    p_check.add_argument("--plain-text", action="store_true", help="Enforce zero Markdown tokens (default on for sms/email/outreach/resume).")
    p_check.add_argument("--markdown", action="store_true", help="Allow Markdown tokens even when --scene is sms/email/outreach/resume.")
    policy = p_check.add_mutually_exclusive_group()
    policy.add_argument("--strict", action="store_true", help="Exit 1 on Track B suggestions as well as defects/fact errors.")
    policy.add_argument("--review", action="store_true", help="Block defects, grammar/calques and failed edit checks; report style for contextual review.")
    p_check.add_argument('--edits', type=Path, help='Apply a local JSON edit plan to the input before review. Never writes the source.')
    p_check.add_argument('--judgments', type=Path, help='Import semantic labels for this exact revision (requires --review).')
    p_check.add_argument("--json", action="store_true", dest="as_json")

    p_prof = sub.add_parser("profile", help="Compute L1 stylometric profile for a corpus or document.")
    p_prof.add_argument("path", type=Path)
    p_prof.add_argument("--json", action="store_true", dest="as_json")

    p_lint = sub.add_parser("lint", help="Run Stage-2 Defect, Privacy & Suggestion lint checks.")
    p_lint.add_argument("path", help="Draft file path or '-' for stdin.")
    p_lint.add_argument("--plain-text", action="store_true", help="Enforce zero Markdown tokens in plain text.")
    p_lint.add_argument("--config", type=Path, help="Path to replica.toml generated by `replica init`.")
    p_lint.add_argument("--privacy", type=Path, default=None, help="Optional privacy.toml (auto-loaded next to --config).")
    p_lint.add_argument("--lexicon", type=Path, default=None, help="Optional personal lexicon.json (auto-loaded next to --config).")
    p_lint.add_argument(
        "--register",
        choices=tuple(REGISTER_L1_LIMITS.keys()),
        default=None,
        help="Register preset controlling L1 punctuation thresholds (overrides config register).",
    )
    p_lint.add_argument("--strict", action="store_true", help="Exit 1 on Track B suggestions as well as defects.")
    p_lint.add_argument("--json", action="store_true", dest="as_json")

    p_learn = sub.add_parser("learn", help="Extract recurring deletions, cadence shifts, or coding-agent session rejections.")
    learn_grp = p_learn.add_mutually_exclusive_group(required=True)
    learn_grp.add_argument("--from-pairs", type=Path, help="Directory with <name>.draft.md and <name>.final.md pairs.")
    learn_grp.add_argument("--from-ledger", type=Path, help="Observer JSONL ledger recorded via `replica observe`.")
    learn_grp.add_argument("--from-git", type=Path, help="Local git repo directory to scan recent .md/.txt commits.")
    learn_grp.add_argument(
        "--from-sessions",
        type=Path,
        help="Claude Code (~/.claude/projects), Codex (~/.codex/sessions), or generic JSONL session log directory/file.",
    )
    p_learn.add_argument("--max-commits", type=int, default=10, help="Recent commits to scan for --from-git.")
    p_learn.add_argument("--max-files", type=int, default=50, help="Maximum JSONL session files to scan for --from-sessions.")
    p_learn.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle when using --apply with --from-sessions.")
    p_learn.add_argument("--apply", action="store_true", help="Write mined session corrections directly into .replica/critiques.jsonl.")
    p_learn.add_argument("--json", action="store_true", dest="as_json")

    p_distill = sub.add_parser(
        "distill",
        help="Render a Delta-Only L3 Cognitive & Stance distillation prompt from training-only voice measurements.",
    )
    p_distill.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")

    p_status = sub.add_parser(
        "status",
        help="Epistemic self-awareness check: report learning progress (0-100), holdout generalization, per-scene readiness, and blind spots.",
    )
    p_status.add_argument(
        "bundle_dir",
        nargs="?",
        type=Path,
        default=None,
        help="Optional .replica/ bundle directory (auto-discovered if omitted).",
    )
    p_status.add_argument("--ledger", type=Path, default=None, help="Optional observe JSONL ledger path.")
    p_status.add_argument("--json", action="store_true", dest="as_json")

    p_score = sub.add_parser(
        "score",
        help="Quantify personal log-odds surprisal (bits), signal-to-fluff ratio, and unanchored claims (single or Before/After).",
    )
    p_score.add_argument("path", nargs="?", default=None, help="Draft file path or '-' for stdin.")
    p_score.add_argument("--text", default=None, help="Inline draft text to score.")
    p_score.add_argument("--stdin", action="store_true", help="Read draft text from stdin.")
    p_score.add_argument("--before", type=Path, default=None, help="Optional earlier draft file to measure Before -> After taste gain.")
    p_score.add_argument("--before-text", default=None, help="Optional earlier draft inline string to measure Before -> After taste gain.")
    p_score.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
    p_score.add_argument("--json", action="store_true", dest="as_json")

    p_arena = sub.add_parser(
        "arena",
        help="Compare three generated drafts or import matched outputs offline; score blind ballots.",
    )
    p_arena.add_argument("tasks", nargs="?", type=Path, default=None, help="Path to arena tasks JSON (defaults to examples/arena_tasks.json).")
    p_arena.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
    p_arena.add_argument("--seed", type=int, default=42, help="Deterministic shuffle seed for blind ballots (default: 42).")
    p_arena.add_argument("--max-retries", type=int, default=2, help="Max repair retries for Replica arm (default: 2).")
    p_arena.add_argument("--out-dir", type=Path, default=None, help="Directory to save blind_ballot.md, blind_key.json, and arena_report.json.")
    p_arena.add_argument("--score-votes", type=Path, default=None, help="Decode a JSON votes file ({task_id: 'A'|'B'|'C'}) instead of running generation.")
    p_arena.add_argument("--key", type=Path, default=None, help="Path to blind_key.json paired with --score-votes.")
    p_arena.add_argument("--provider", choices=VALID_PROVIDERS, default="auto")
    p_arena.add_argument("--base-url", default=None)
    p_arena.add_argument("--model", default=None)
    p_arena.add_argument("--api-key-env", default=None)
    p_arena.add_argument("--dry-run", action="store_true", help="Preview sealed arena plan and resolved BYOK config offline.")
    p_arena.add_argument("--json", action="store_true", dest="as_json")

    p_eval = sub.add_parser("eval", help="Evaluate FP rate, slop recall, and fact parity against benchmarks/ or a local corpus.")
    p_eval.add_argument("manifest", nargs="?", type=Path, default=None, help="Path to benchmark manifest.toml or directory.")
    p_eval.add_argument("--corpus", type=Path, default=None, help="Evaluate false-positive rate over any local .md/.txt directory.")
    p_eval.add_argument("--register", choices=tuple(REGISTER_L1_LIMITS.keys()), default="general")
    p_eval.add_argument("--config", type=Path, default=None, help="Optional replica.toml for --corpus evaluation.")
    p_eval.add_argument("--plain-text", action="store_true", help="Enable plain-text Markdown check during --corpus evaluation.")
    p_eval.add_argument("--max-fp-rate", type=float, default=0.05)
    p_eval.add_argument("--min-recall", type=float, default=0.90)
    p_eval.add_argument("--json", action="store_true", dest="as_json")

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

    p_crit = sub.add_parser("critique", help="Manage personal critique precedents and render cold-critic review prompts.")
    crit_sub = p_crit.add_subparsers(dest="crit_cmd", required=True)

    p_cadd = crit_sub.add_parser("add", help="Record a human critique precedent in .replica/critiques.jsonl.")
    p_cadd.add_argument("--bundle", type=Path, default=None, help="Optional .replica/ bundle (auto-discovered if omitted).")
    p_cadd.add_argument("--category", choices=VALID_CRITIQUE_CATEGORIES, required=True)
    p_cadd.add_argument("--reason", required=True, help="Why the span failed (substance, structure, or voice).")
    p_cadd.add_argument("--bad", default="", dest="bad_span", help="Optional rejected phrase or snippet.")
    p_cadd.add_argument("--good", default="", dest="preferred", help="Optional preferred rewrite or rule.")
    p_cadd.add_argument("--scene", choices=VALID_CRITIQUE_SCENES, default="all")
    p_cadd.add_argument("--json", action="store_true", dest="as_json")

    p_clist = crit_sub.add_parser("list", help="List recorded critique precedents.")
    p_clist.add_argument("--bundle", type=Path, default=None)
    p_clist.add_argument("--scene", choices=VALID_CRITIQUE_SCENES, default=None)
    p_clist.add_argument("--category", choices=VALID_CRITIQUE_CATEGORIES, default=None)
    p_clist.add_argument("--json", action="store_true", dest="as_json")

    p_cprompt = crit_sub.add_parser("prompt", help="Render an isolated Cold Critic audit prompt for a draft.")
    p_cprompt.add_argument("path", nargs="?", default=None, help="Draft file path or '-' for stdin.")
    p_cprompt.add_argument("--text", default=None)
    p_cprompt.add_argument("--stdin", action="store_true")
    p_cprompt.add_argument("--bundle", type=Path, default=None)
    p_cprompt.add_argument("--scene", choices=tuple(VALID_SCENES) + ("general", "notes"), default="email")
    p_cprompt.add_argument("--plain-text", action="store_true")
    p_cprompt.add_argument("--markdown", action="store_true")

    p_norm = sub.add_parser(
        "normative",
        help="v0.5 packaging detector (flags obvious LLM packaging; does NOT judge overall quality) & matched-fact benchmark.",
    )
    norm_sub = p_norm.add_subparsers(dest="norm_cmd", required=True)

    p_nscore = norm_sub.add_parser("score", help="Flag obvious packaging (shells, faux-rigor, metric walls) with diagnostics.")
    p_nscore.add_argument("path", nargs="?", default=None, help="File path or '-' for stdin.")
    p_nscore.add_argument("--text", default=None)
    p_nscore.add_argument("--stdin", action="store_true")
    p_nscore.add_argument("--bundle", type=Path, default=None)
    p_nscore.add_argument("--json", action="store_true", dest="as_json")

    p_nbench = norm_sub.add_parser(
        "benchmark",
        help="Evaluate Replica v0.4 (1D) vs Replica v0.5 (2D Normative) and optional blind LLM judges on matched-fact pairs.",
    )
    p_nbench.add_argument("--pairs", type=Path, default=None, help="Path to matched-fact pairs JSON.")
    p_nbench.add_argument("--bundle", type=Path, default=None)
    p_nbench.add_argument("--judge-votes", type=Path, default=None, help="Optional JSON file of position-swapped LLM judge runs.")
    p_nbench.add_argument("--json", action="store_true", dest="as_json")

    p_nsheet = norm_sub.add_parser("export-blind-sheet", help="Export anonymized blind A/B or reference-free pointwise sheet.")
    p_nsheet.add_argument("--pairs", type=Path, default=None)
    p_nsheet.add_argument("--reverse-order", action="store_true", help="Mirror-swap Candidate 1 and Candidate 2.")
    p_nsheet.add_argument(
        "--pointwise-cohort",
        choices=("alpha", "beta", "gamma", "delta"),
        default=None,
        help="Export disjoint reference-free pointwise sheet (alpha, beta, gamma, or delta) with zero project co-occurrence.",
    )

    p_ndiff = norm_sub.add_parser(
        "diff",
        help="Reference-anchored revision audit: check bullet collapse, dropped anchors, epistemic erosion, and added inflation.",
    )
    p_ndiff.add_argument("--source", type=Path, default=None, help="Source/original text file.")
    p_ndiff.add_argument("--candidate", type=Path, default=None, help="Revised/candidate text file.")
    p_ndiff.add_argument("--source-text", default=None, help="Inline source text.")
    p_ndiff.add_argument("--candidate-text", default=None, help="Inline candidate text.")
    p_ndiff.add_argument("--bundle", type=Path, default=None)
    p_ndiff.add_argument("--json", action="store_true", dest="as_json")

    p_ind = sub.add_parser(
        "induce",
        help="Phase 3 active boundary principle induction & sealed holdout falsification gate.",
    )
    ind_sub = p_ind.add_subparsers(dest="ind_cmd", required=True)

    p_iballot = ind_sub.add_parser("export-ballot", help="Render a <2 min zero-hint human A/B ballot from pairs JSON.")
    p_iballot.add_argument("pairs", type=Path, help="Path to pairs JSON (with 'pairs' list or top-level list).")
    p_iballot.add_argument("--title", default="Replica v0.5 Phase 3 — 10-Pair Human Boundary Ballot (< 2 min)")
    p_iballot.add_argument("--out", type=Path, default=None, help="Optional Markdown file path to write.")

    p_icomp = ind_sub.add_parser("compile", help="Induce and train-LOOCV-prune executable principles from human A/B labels.")
    p_icomp.add_argument("--pairs", type=Path, required=True, help="Training pairs JSON.")
    p_icomp.add_argument("--labels", type=Path, required=True, help="Human labels JSON ([{id, winner, reason?}, ...]).")
    p_icomp.add_argument("--max-principles", type=int, default=8)
    p_icomp.add_argument("--min-precision", type=float, default=0.65)
    p_icomp.add_argument("--out", type=Path, default=None, help="Optional JSON path to save compiled principles.")
    p_icomp.add_argument("--json", action="store_true", dest="as_json")

    p_ieval = ind_sub.add_parser("evaluate", help="Evaluate frozen induced principles ONCE on a sealed holdout set.")
    p_ieval.add_argument("--principles", type=Path, required=True, help="Compiled principles JSON from 'replica induce compile'.")
    p_ieval.add_argument("--holdout", type=Path, required=True, help="Sealed holdout pairs JSON.")
    p_ieval.add_argument("--labels", type=Path, required=True, help="Holdout labels JSON.")
    p_ieval.add_argument("--min-accuracy", type=float, default=0.80)
    p_ieval.add_argument("--min-kappa", type=float, default=0.60)
    p_ieval.add_argument("--json", action="store_true", dest="as_json")

    p_iapply = ind_sub.add_parser(
        "apply",
        help="Install verified compiled principles into .replica/normative_principles.json for pack & diff.",
    )
    p_iapply.add_argument("--principles", type=Path, required=True, help="Compiled principles JSON.")
    p_iapply.add_argument("--bundle", type=Path, default=None, help="Target .replica/ bundle (auto-discovered if omitted).")
    p_iapply.add_argument("--json", action="store_true", dest="as_json")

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
            author_filter=args.author_filter,
            bundle=args.bundle,
        )
        if args.as_json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(f"Generated config: {summary['config_path']}")
            print(f"Generated voice card: {summary['voice_card_path']}")
            if summary["bundle_files"]:
                print(f"Bundle files ready: {len(summary['bundle_files'])} under {args.out}")
            print(
                f"Indexed {summary['doc_count']} docs ({summary['register_counts']}) | "
                f"selected {summary['selected_exemplars']} exemplars | register={summary['register']}"
            )
            if summary["skew_warning"]:
                print("WARNING: Corpus is heavily skewed toward informal notes while target register is 'email'; Tier-3 notes were quarantined from exemplars.")
        return 0

    if args.command == "quickstart":
        source_path = args.source or (_resolve_examples_dir() / "demo_corpus")
        summary = compile_voice_kit(
            source_path,
            args.out,
            register=args.register,
            max_shots=args.shots,
            author_label=args.author_label,
            author_filter=args.author_filter,
            bundle=True,
        )
        if args.as_json:
            print(json.dumps({"source": str(source_path), **summary}, ensure_ascii=False, indent=2))
        else:
            print(f"Replica bundle ready at: {args.out} (from {source_path})")
            print(
                f"Compiled {summary['doc_count']} docs -> {summary['selected_exemplars']} clean exemplars + "
                f"{len(summary['bundle_files'])} identity/memory files."
            )
            print("\nNext steps (BYOK standalone CLI or AI coding agent):")
            print(f"  1) Pack a scene:  PYTHONPATH=src python3 -m replica pack {args.out} --scene email --topic example")
            print(f'  2) BYOK draft:    OPENAI_API_KEY=... PYTHONPATH=src python3 -m replica draft --bundle {args.out} --scene email "回复项目进展"')
            print(f"  3) Lint outbound: PYTHONPATH=src python3 -m replica lint <draft.txt> --config {args.out}/replica.toml --plain-text --strict")
            print('  4) Agent 1-liner: "Read .replica/ via replica skill, reply to this message in my voice, and run replica check before showing me."')
        return 0

    if args.command in ("draft", "rewrite"):
        if args.bundle is not None:
            bundle_dir = Path(args.bundle)
            if not bundle_dir.is_dir():
                raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")
        else:
            try:
                bundle_dir = find_replica_bundle()
            except FileNotFoundError:
                bundle_dir = None

        if args.command == "draft":
            if args.prompt is not None:
                instruction = args.prompt
            elif args.stdin or not sys.stdin.isatty():
                instruction = sys.stdin.read().strip()
            else:
                parser.error("Provide a prompt string or pipe via --stdin to 'replica draft'.")
            source_text = None
            before_txt = args.before_text
            if before_txt is None and args.before is not None:
                before_txt = args.before.read_text(encoding="utf-8")
        else:
            if args.text is not None:
                source_text = args.text
            elif args.stdin or args.path == "-":
                source_text = sys.stdin.read()
            elif args.path is not None:
                if args.out and (args.out.resolve() == Path(args.path).resolve() or (args.out.exists() and args.out.samefile(args.path))):
                    parser.error('Choose a separate output file to preserve the original.')
                with Path(args.path).open(encoding='utf-8', newline='') as src:
                    source_text = src.read()
            elif not sys.stdin.isatty():
                source_text = sys.stdin.read()
            else:
                parser.error("Provide a source file, --text, or --stdin to 'replica rewrite'.")
            instruction = args.instruction
            before_txt = None

        plain_text = False if args.markdown else (True if args.plain_text else None)
        res = run_byok_pipeline(
            mode=args.command,
            instruction=instruction,
            scene=args.scene,
            bundle_dir=bundle_dir,
            to=args.to,
            topic=args.topic,
            shots=args.shots,
            source_text=source_text,
            before_text=before_txt,
            plain_text=plain_text,
            strict=not args.no_strict,
            minimal=args.command == 'rewrite' and args.minimal,
            max_retries=max(0, args.max_retries),
            dry_run=args.dry_run,
            provider=args.provider,
            base_url=args.base_url,
            model=args.model,
            api_key_env=args.api_key_env,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
        )
        if args.out is not None and res['ok'] and not res["dry_run"] and res["text"]:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            text = res['text'] if args.command == 'rewrite' and args.minimal else res['text'] + '\n'
            args.out.write_text(text, encoding='utf-8', newline='')

        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif res["dry_run"]:
            llm = res["llm"]
            print(f"# Replica BYOK Dry Run ({res['mode']} | scene={res['scene']})")
            print(f"provider={llm['provider']} | model={llm['model']} | base_url={llm['base_url']} | key_source={llm['key_source']}")
            for msg in res["messages"]:
                print(f"\n--- {msg['role'].upper()} ---\n{msg['content']}")
        else:
            if res["privacy_blocked"]:
                print(
                    "ERROR: Output blocked by privacy.toml gate after repair retries; raw text withheld.",
                    file=sys.stderr,
                )
            else:
                print(res["text"])
                for retained in res.get('retained', []):
                    print(f"Kept L{retained['line']}: {retained['reason']}", file=sys.stderr)
                if not res["ok"]:
                    gate = res["gate"]
                    print(
                        f"WARNING: Gate still reported defects={len(gate['must_fix'])} "
                        f"suggestions={len(gate['suggestions'])} after {res['attempts']} attempt(s).",
                        file=sys.stderr,
                    )
        return 0 if res["ok"] else 1

    if args.command == "ingest":
        if args.text is not None:
            raw_text = args.text
        elif args.stdin or str(args.path or "") == "-":
            raw_text = sys.stdin.read()
        elif args.path is not None:
            raw_text = args.path.read_text(encoding="utf-8")
        elif not sys.stdin.isatty():
            raw_text = sys.stdin.read()
        else:
            parser.error("Provide --text, --stdin, or a file path to 'replica ingest'.")
        bundle_dir = args.bundle or find_replica_bundle()
        res = ingest_gold_exemplar(
            bundle_dir,
            raw_text,
            scene=args.scene,
            label=args.label,
            tier=args.tier,
            force=args.force,
        )
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif res["privacy_blocked"] or res.get("quality_blocked"):
            print(f"ERROR: {res['message']}", file=sys.stderr)
        elif res["duplicate"]:
            print(f"Already present as {res['exemplar_id']} in {res['voice_card_path']}")
        else:
            print(
                f"Promoted gold exemplar {res['exemplar_id']} (scene={res['scene']}, tier={res['tier']}) "
                f"into {res['voice_card_path']} (lexicon_chars={res['lexicon_chars']})"
            )
        return 0 if res["ok"] else 1

    if args.command == "pack":
        bundle_dir = args.bundle_dir or find_replica_bundle()
        res = pack_scene(
            bundle_dir,
            scene=args.scene,
            to=args.to,
            topic=args.topic,
            allow_private=args.allow_private,
            max_exemplars=args.shots,
            compact=args.compact,
        )
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(res["markdown"], encoding="utf-8")
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(res["markdown"])
        return 0

    if args.command == "check":
        revision = None
        if args.edits:
            if args.before is not None or args.before_text is not None or args.strict:
                parser.error('--edits already compares against the input in review mode')
            args.review = True
        if args.judgments and not args.review:
            parser.error('--judgments requires --review')
        if args.text is not None:
            text = args.text
        elif args.stdin or args.path == "-":
            text = sys.stdin.read()
        elif args.path is not None:
            with Path(args.path).open(encoding='utf-8', newline='') as src:
                text = src.read()
        elif not sys.stdin.isatty():
            text = sys.stdin.read()
        else:
            parser.error("Provide --text, --stdin, or a file path (or '-' for stdin) to 'replica check'.")

        if args.edits:
            args.before_text = text
            try:
                revision = apply_edits(text, json.loads(args.edits.read_text(encoding='utf-8')))
            except (OSError, ValueError) as exc:
                parser.error(str(exc))
            text = revision['text']

        if args.bundle is not None:
            bundle_dir = Path(args.bundle)
            if not bundle_dir.is_dir():
                raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")
        else:
            try:
                bundle_dir = find_replica_bundle()
            except FileNotFoundError:
                bundle_dir = None

        cfg = None
        priv = None
        lex = None
        if bundle_dir is not None:
            toml_p = bundle_dir / "replica.toml"
            priv_p = bundle_dir / "privacy.toml"
            lex_p = bundle_dir / "lexicon.json"
            if toml_p.exists():
                cfg = load_linter_config(toml_p)
            if priv_p.exists():
                priv = load_privacy_config(priv_p)
            if lex_p.exists():
                lex = load_personal_lexicon(lex_p)

        register = SCENE_TO_REGISTER.get(args.scene) or args.scene
        l1_limits = (
            cfg["l1_limits"]
            if (cfg and cfg["register"] == register and cfg["l1_limits"])
            else None
        )
        disabled_rules = list(cfg["disabled_rules"]) if cfg else []
        # Never enforce hardcoded punctuation caps when there is no calibrated
        # profile for this register — avoids forcing natural prose into awkward
        # workarounds (e.g., swapping '、' for repeated '和/与').
        if l1_limits is None and "l1-punctuation-drift" not in disabled_rules:
            disabled_rules.append("l1-punctuation-drift")
        plain_text = False if args.markdown else bool(args.plain_text or args.scene in ("sms", "email", "outreach", "resume"))

        res = lint_text(
            text,
            plain_text=plain_text,
            register=register,
            l1_limits=l1_limits,
            extra_banned=cfg["extra_banned"] if cfg else None,
            disabled_rules=disabled_rules or None,
            privacy_terms=priv["blocked_terms"] if priv else None,
            privacy_patterns=priv["blocked_patterns"] if priv else None,
            personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
        )

        before_txt = None
        if args.before_text is not None:
            before_txt = args.before_text
        elif args.before is not None:
            before_txt = args.before.read_text(encoding="utf-8")
        if args.review:
            res["defects"], res["suggestions"] = review_findings(res)
            leaks = [d for d in res["defects"] if d["rule_id"] == "privacy-leak"]
            if before_txt and priv:
                leaks.extend(check_privacy(before_txt, blocked_terms=priv["blocked_terms"], blocked_patterns=priv["blocked_patterns"]))
                if revision:
                    leaks.extend(check_privacy(json.dumps(revision['applied'], ensure_ascii=False), blocked_terms=priv['blocked_terms'], blocked_patterns=priv['blocked_patterns']))
            if leaks:
                print(json.dumps({"ok": False, "must_fix": leaks, "suggestions": [], "privacy_blocked": True})
                      if args.as_json else "CHECK_STATUS=FAILED privacy-leak (draft or reference withheld)")
                return 1
        fact_gate = verify_edit(before_txt, text) if before_txt is not None else None

        taste = score_information_taste(
            text,
            personal_term_counts=lex["term_counts"] if lex else None,
            personal_corpus_chars=lex["corpus_non_ws_chars"] if lex else 0,
        )
        ok = (
            not res["defects"]
            and not (args.strict and bool(res["suggestions"]))
            and (fact_gate is None or bool(fact_gate["ok"]))
        )
        payload = {
            "ok": ok,
            "scene": args.scene,
            "register": register,
            "bundle": str(bundle_dir) if bundle_dir else None,
            "lexicon_active": bool(lex and lex["active"]),
            "must_fix": res["defects"],
            "suggestions": res["suggestions"],
            "fact_gate": fact_gate,
            "taste": {
                "taste_signal_index": taste["taste_signal_index"],
                "signal_to_fluff_ratio": taste["signal_to_fluff_ratio"],
                "foreign_surprisal_bits_per_100c": taste["personal_log_odds"]["foreign_surprisal_bits_per_100c"],
                "unanchored_claims": taste["unanchored_claims"],
            },
        }
        if args.review:
            if revision:
                payload.update(revision)
            try:
                judgments = json.loads(args.judgments.read_text(encoding='utf-8')) if args.judgments else None
                attach_indicators(payload, text, res['profile'], cfg, before_txt, judgments)
            except (OSError, ValueError) as exc:
                parser.error(str(exc))
            if before_txt is not None:
                payload["changes"] = list(difflib.unified_diff(
                    before_txt.splitlines(), text.splitlines(), "before", "after", n=0, lineterm="",
                ))
        if args.as_json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            for item in res["defects"] + res["suggestions"]:
                tag = item.get("action", item["tier"]).upper()
                print(f"[{tag}] L{item['line']} {item['rule_id']}: {item['message']} | {item['quote']}")
            if args.review:
                if revision:
                    for item in revision['retained']:
                        print(f"Kept L{item['line']}: {item['reason']}")
                print(format_indicators(payload['indicators']))
                for line in payload.get("changes", []):
                    print(line)
            if fact_gate and not fact_gate["ok"]:
                print(
                    f"[FACT] dropped={fact_gate['dropped']} | fabricated={fact_gate['fabricated']} | "
                    f"second_order_slop={fact_gate['second_order_slop']}"
                )
            print(f"CHECK_STATUS={'OK' if ok else 'FAILED'} defects={len(res['defects'])} suggestions={len(res['suggestions'])}")
        return 0 if ok else 1

    if args.command == "learn":
        if args.from_sessions is not None:
            bundle_dir: Path | None = args.bundle
            if args.apply and bundle_dir is None:
                bundle_dir = find_replica_bundle()
            session_res = mine_session_corrections(
                args.from_sessions,
                max_files=args.max_files,
                bundle_dir=bundle_dir,
                apply=args.apply,
            )
            if args.as_json:
                print(json.dumps(session_res, ensure_ascii=False, indent=2))
            else:
                print(format_session_learn_report(session_res))
            return 0
        if args.from_pairs is not None:
            pairs = load_pairs_from_dir(args.from_pairs)
        elif args.from_ledger is not None:
            pairs = load_pairs_from_ledger(args.from_ledger)
        else:
            pairs = load_pairs_from_git(args.from_git, max_commits=args.max_commits)
        analysis = analyze_edit_pairs(pairs)
        if args.as_json:
            print(json.dumps(analysis, ensure_ascii=False, indent=2))
        else:
            print(format_learn_report(analysis))
        return 0

    if args.command == "distill":
        bundle_dir = args.bundle or find_replica_bundle()
        print(render_distill_prompt(bundle_dir))
        return 0

    if args.command == "status":
        bundle_dir = args.bundle_dir or find_replica_bundle()
        report = diagnose_bundle_readiness(bundle_dir, ledger_path=args.ledger)
        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_status_markdown(report))
        return 0

    if args.command == "score":
        if args.text is not None:
            text = args.text
        elif args.stdin or args.path == "-":
            text = sys.stdin.read()
        elif args.path is not None:
            text = Path(args.path).read_text(encoding="utf-8")
        elif not sys.stdin.isatty():
            text = sys.stdin.read()
        else:
            parser.error("Provide --text, --stdin, or a file path to 'replica score'.")

        if args.bundle is not None:
            bundle_dir = args.bundle
        else:
            try:
                bundle_dir = find_replica_bundle()
            except FileNotFoundError:
                bundle_dir = None

        lex = None
        holdout_prof = None
        if bundle_dir is not None:
            lex_p = bundle_dir / "lexicon.json"
            if lex_p.exists():
                lex = load_personal_lexicon(lex_p)
            hp = bundle_dir / "holdout.json"
            if hp.exists():
                hp_data = json.loads(hp.read_text(encoding="utf-8"))
                if isinstance(hp_data.get("holdout_profile"), dict):
                    holdout_prof = hp_data["holdout_profile"]

        before_txt = args.before_text
        if before_txt is None and args.before is not None:
            before_txt = args.before.read_text(encoding="utf-8")

        if before_txt is not None:
            comp = compare_before_after_taste(
                before_txt,
                text,
                personal_term_counts=lex["term_counts"] if lex else None,
                personal_corpus_chars=lex["corpus_non_ws_chars"] if lex else 0,
                reference_profile=holdout_prof,
            )
            if args.as_json:
                print(json.dumps(comp, ensure_ascii=False, indent=2))
            else:
                d = comp["delta"]
                print(
                    f"# Replica Before -> After Taste Gain\n\n"
                    f"- **Taste & Signal Index**: `{comp['before']['taste_signal_index']}` -> `{comp['after']['taste_signal_index']}` (`{d['taste_signal_index']:+.1f}`)\n"
                    f"- **Signal-to-Fluff Ratio**: `{comp['before']['signal_to_fluff_ratio']}x` -> `{comp['after']['signal_to_fluff_ratio']}x` (`{d['signal_to_fluff_ratio']:+.3f}x`)\n"
                    f"- **Personal Log-Odds Surprisal**: `{comp['before']['personal_log_odds']['foreign_surprisal_bits_per_100c']}` -> `{comp['after']['personal_log_odds']['foreign_surprisal_bits_per_100c']}` bits/100c (`{d['foreign_surprisal_bits_per_100c']:+.3f}`)\n"
                    f"- **Unanchored Claims**: `{len(comp['before']['unanchored_claims'])}` -> `{len(comp['after']['unanchored_claims'])}` (`{d['unanchored_claims']:+d}`)\n"
                    f"- **Verifiable Anchors**: `{comp['before']['verifiable_anchors']['total']}` -> `{comp['after']['verifiable_anchors']['total']}` (`{d['verifiable_anchors']:+d}`)"
                )
            return 0

        sc = score_information_taste(
            text,
            personal_term_counts=lex["term_counts"] if lex else None,
            personal_corpus_chars=lex["corpus_non_ws_chars"] if lex else 0,
            reference_profile=holdout_prof,
        )
        if args.as_json:
            print(json.dumps(sc, ensure_ascii=False, indent=2))
        else:
            label = str(args.path) if args.path and args.path != "-" else "Draft"
            print(format_taste_score_markdown(sc, label=label))
        return 0

    if args.command == "arena":
        if args.score_votes is not None:
            if args.key is None:
                parser.error("--key <blind_key.json> is required with --score-votes.")
            votes = json.loads(args.score_votes.read_text(encoding="utf-8"))
            key_data = json.loads(args.key.read_text(encoding="utf-8"))
            scored = score_blind_votes(votes, key_data)
            print(json.dumps(scored, ensure_ascii=False, indent=2))
            return 0

        if args.bundle is not None:
            bundle_dir = args.bundle
        else:
            try:
                bundle_dir = find_replica_bundle()
            except FileNotFoundError:
                bundle_dir = None
        tasks_path = args.tasks or (_resolve_examples_dir() / "arena_tasks.json")
        res = run_arena(
            tasks_path,
            bundle_dir=bundle_dir,
            seed=args.seed,
            max_retries=max(0, args.max_retries),
            dry_run=args.dry_run,
            provider=args.provider,
            base_url=args.base_url,
            model=args.model,
            api_key_env=args.api_key_env,
            out_dir=args.out_dir,
        )
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(format_arena_markdown(res))
        return 0

    if args.command == "eval":
        if args.corpus is not None:
            res = evaluate_corpus_dir(
                args.corpus,
                register=args.register,
                config_path=args.config,
                plain_text=args.plain_text,
                max_fp_rate=args.max_fp_rate,
            )
        else:
            manifest_path = args.manifest or _resolve_benchmarks_manifest()
            res = evaluate_benchmark(
                manifest_path,
                max_fp_rate=args.max_fp_rate,
                min_recall=args.min_recall,
            )
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(format_eval_report(res))
        return 0 if res["ok"] else 1

    if args.command == "profile":
        texts = parse_corpus_file(args.path)
        prof = profile_texts(texts)
        if args.as_json:
            print(json.dumps(prof, ensure_ascii=False, indent=2))
        else:
            print(format_markdown_report(prof, args.path.name))
        return 0

    if args.command == "lint":
        text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8")
        cfg = load_linter_config(args.config) if args.config else None
        priv_path = args.privacy
        if priv_path is None and args.config is not None:
            sibling = args.config.parent / "privacy.toml"
            if sibling.exists():
                priv_path = sibling
        priv = load_privacy_config(priv_path) if priv_path is not None else None
        lex_path = args.lexicon
        if lex_path is None and args.config is not None:
            sibling_lex = args.config.parent / "lexicon.json"
            if sibling_lex.exists():
                lex_path = sibling_lex
        lex = load_personal_lexicon(lex_path) if lex_path is not None else None
        register = args.register or (cfg["register"] if cfg else "general")
        res = lint_text(
            text,
            plain_text=args.plain_text,
            register=register,
            l1_limits=cfg["l1_limits"] if cfg else None,
            extra_banned=cfg["extra_banned"] if cfg else None,
            disabled_rules=cfg["disabled_rules"] if cfg else None,
            privacy_terms=priv["blocked_terms"] if priv else None,
            privacy_patterns=priv["blocked_patterns"] if priv else None,
            personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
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

    if args.command == "critique":
        bundle_dir = args.bundle or find_replica_bundle()
        if args.crit_cmd == "add":
            rec = add_critique(
                bundle_dir,
                category=args.category,
                reason=args.reason,
                bad_span=args.bad_span,
                preferred=args.preferred,
                scene=args.scene,
            )
            if args.as_json:
                print(json.dumps(rec, ensure_ascii=False, indent=2))
            else:
                print(f"Recorded critique {rec['id']} [{rec['category']}/{rec['scene']}] in {bundle_dir / 'critiques.jsonl'}")
            return 0
        if args.crit_cmd == "list":
            rows = load_critiques(bundle_dir, scene=args.scene, category=args.category)
            if args.as_json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                print(format_critiques_markdown(rows))
            return 0
        if args.crit_cmd == "prompt":
            if args.text is not None:
                draft = args.text
            elif args.stdin or args.path == "-":
                draft = sys.stdin.read()
            elif args.path is not None:
                draft = Path(args.path).read_text(encoding="utf-8")
            elif not sys.stdin.isatty():
                draft = sys.stdin.read()
            else:
                parser.error("Provide --text, --stdin, or a file path to 'replica critique prompt'.")
            toml_p = bundle_dir / "replica.toml"
            priv_p = bundle_dir / "privacy.toml"
            lex_p = bundle_dir / "lexicon.json"
            cfg = load_linter_config(toml_p) if toml_p.exists() else None
            priv = load_privacy_config(priv_p) if priv_p.exists() else None
            lex = load_personal_lexicon(lex_p) if lex_p.exists() else None
            register = SCENE_TO_REGISTER.get(args.scene) or args.scene
            plain_text = False if args.markdown else bool(args.plain_text or args.scene in ("sms", "email", "outreach", "resume"))
            lint_res = lint_text(
                draft,
                plain_text=plain_text,
                register=register,
                l1_limits=cfg["l1_limits"] if (cfg and cfg["register"] == register) else None,
                extra_banned=cfg["extra_banned"] if cfg else None,
                disabled_rules=cfg["disabled_rules"] if cfg else None,
                privacy_terms=priv["blocked_terms"] if priv else None,
                privacy_patterns=priv["blocked_patterns"] if priv else None,
                personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
            )
            if any(d["rule_id"] == "privacy-leak" for d in lint_res["defects"]):
                print("Privacy gate blocked critic prompt; draft withheld.", file=sys.stderr)
                return 1
            critiques = load_critiques(bundle_dir, scene=args.scene, limit=15)
            print(
                render_critic_prompt(
                    draft=draft,
                    scene=args.scene,
                    lint_result=lint_res,
                    critiques=critiques,
                    lexicon_active=bool(lex and lex["active"]),
                )
            )
            return 0

    if args.command == "normative":
        if args.norm_cmd == "export-blind-sheet":
            pairs_path = args.pairs or _resolve_normative_pairs()
            raw = json.loads(pairs_path.read_text(encoding="utf-8"))
            pairs = raw["pairs"] if isinstance(raw, dict) else raw
            if args.pointwise_cohort is not None:
                split = build_split_cohort_pointwise_prompts(pairs)
                print(split[f"{args.pointwise_cohort}_prompt"])
            else:
                print(build_blind_judge_prompts(pairs, reverse_order=args.reverse_order))
            return 0

        bundle_dir = args.bundle
        if bundle_dir is None:
            try:
                bundle_dir = find_replica_bundle()
            except FileNotFoundError:
                bundle_dir = None
        term_counts = None
        corpus_chars = 0
        if bundle_dir is not None and (bundle_dir / "lexicon.json").is_file():
            lex_data = json.loads((bundle_dir / "lexicon.json").read_text(encoding="utf-8"))
            term_counts = lex_data.get("term_counts")
            corpus_chars = int(lex_data.get("corpus_chars", 0))

        if args.norm_cmd == "score":
            if args.text is not None:
                draft = args.text
            elif args.stdin or args.path == "-":
                draft = sys.stdin.read()
            elif args.path is not None:
                draft = Path(args.path).read_text(encoding="utf-8")
            elif not sys.stdin.isatty():
                draft = sys.stdin.read()
            else:
                parser.error("Provide --text, --stdin, or a file path to 'replica normative score'.")
            res = score_normative_goodness(
                draft,
                personal_term_counts=term_counts,
                personal_corpus_chars=corpus_chars,
            )
            if args.as_json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print(f"# Replica v0.5 Normative Quality Scorecard")
                print(f"- **Normative Goodness Score `G(x)`**: `{res['normative_g_score']}` (`{res['verdict']}`)")
                f = res["features"]
                print(
                    f"- **Structural Profile**: items=`{f['item_count']}`, avg_units=`{f['avg_item_units']}`, "
                    f"bold/item=`{f['bold_per_item']}`, metrics/100u=`{f['metric_density_per_100u']}`, "
                    f"shells/100u=`{f['conceptual_shell_rate_per_100u']}`, faux_rigor/100u=`{f['faux_rigor_rate_per_100u']}`"
                )
                if res["diagnostics"]:
                    print("- **Actionable Diagnostics**:")
                    for d in res["diagnostics"]:
                        print(f"  - {d}")
                else:
                    print("- **Actionable Diagnostics**: None (no obvious packaging detected; this does not judge overall quality).")
            return 0

        if args.norm_cmd == "diff":
            src_txt = (
                args.source_text
                if args.source_text is not None
                else (args.source.read_text(encoding="utf-8") if args.source is not None else None)
            )
            cand_txt = (
                args.candidate_text
                if args.candidate_text is not None
                else (args.candidate.read_text(encoding="utf-8") if args.candidate is not None else None)
            )
            if src_txt is None or cand_txt is None:
                parser.error("Provide both --source/--source-text and --candidate/--candidate-text to 'replica normative diff'.")
            audit = compare_revision(
                src_txt,
                cand_txt,
                personal_term_counts=term_counts,
                personal_corpus_chars=corpus_chars,
                compiled_principles=load_bundle_principles(bundle_dir),
            )
            if args.as_json:
                print(json.dumps(audit, ensure_ascii=False, indent=2))
            else:
                print(format_revision_audit_markdown(audit))
            return 0

        if args.norm_cmd == "benchmark":
            pairs_path = args.pairs or _resolve_normative_pairs()
            jruns = None
            pwruns = None
            if args.judge_votes is not None:
                loaded_j = json.loads(args.judge_votes.read_text(encoding="utf-8"))
                if isinstance(loaded_j, dict):
                    jruns = loaded_j.get("judge_runs")
                    pwruns = loaded_j.get("pointwise_runs")
                else:
                    jruns = loaded_j
            rep = evaluate_matched_pairs(
                pairs_path,
                personal_term_counts=term_counts,
                personal_corpus_chars=corpus_chars,
                judge_runs=jruns,
                pointwise_runs=pwruns,
            )
            if args.as_json:
                print(json.dumps(rep, ensure_ascii=False, indent=2))
            else:
                print(format_normative_benchmark_markdown(rep))
            return 0

    if args.command == "induce":
        def _load_list(p: Path, key: str) -> list[dict]:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return list(raw[key])
            return list(raw)

        if args.ind_cmd == "export-ballot":
            pairs = _load_list(args.pairs, "pairs")
            md = render_human_ballot_markdown(pairs, title=args.title)
            if args.out is not None:
                args.out.write_text(md, encoding="utf-8")
                print(f"Wrote ballot ({len(pairs)} pairs) to {args.out}")
            else:
                print(md)
            return 0

        if args.ind_cmd == "compile":
            pairs = _load_list(args.pairs, "pairs")
            labels = _load_list(args.labels, "labels")
            compiled = induce_principles(
                pairs,
                labels,
                max_principles=args.max_principles,
                min_precision=args.min_precision,
            )
            if args.out is not None:
                args.out.write_text(json.dumps(compiled, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if args.as_json:
                print(json.dumps(compiled, ensure_ascii=False, indent=2))
            else:
                print(format_induction_report_markdown(compiled))
            return 0

        if args.ind_cmd == "evaluate":
            compiled = json.loads(args.principles.read_text(encoding="utf-8"))
            holdout = _load_list(args.holdout, "pairs")
            labels = _load_list(args.labels, "labels")
            ev = evaluate_induced_principles(
                compiled,
                holdout,
                labels,
                min_accuracy=args.min_accuracy,
                min_kappa=args.min_kappa,
            )
            if args.as_json:
                print(json.dumps(ev, ensure_ascii=False, indent=2))
            else:
                print(format_induction_report_markdown(compiled, ev))
            return 0 if ev["gate_passed"] else 1

        if args.ind_cmd == "apply":
            bundle_dir = args.bundle or find_replica_bundle()
            compiled = json.loads(args.principles.read_text(encoding="utf-8"))
            saved = apply_principles_to_bundle(compiled, bundle_dir)
            if args.as_json:
                print(json.dumps({"ok": True, "path": str(saved), "count": len(compiled.get("principles", []))}, ensure_ascii=False, indent=2))
            else:
                print(f"Installed {len(compiled.get('principles', []))} normative principles into {saved}")
            return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

"""Sealed 3-arm end-to-end blind evaluation arena (Bare LLM vs Generic Humanizer vs Replica)."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Callable

from .linter import (
    lint_text,
    load_linter_config,
    load_personal_lexicon,
    load_privacy_config,
    verify_edit,
)
from .llm import call_byok_chat, resolve_byok_config, run_byok_pipeline
from .packer import SCENE_TO_REGISTER
from .stylometry import cadence_distance, profile_texts

ARMS = ("bare_llm", "generic_humanizer", "replica")

_GENERIC_HUMANIZER_SYSTEM = (
    "You are a skilled human editor. Write naturally without AI clichés "
    "(avoid words like '值得注意的是', '赋能', '闭环', '顺颂商祺', 'delve', 'seamlessly', 'tapestry'). "
    "Output only the final text directly."
)


def _exact_two_sided_sign_p(wins: int, losses: int) -> float:
    """Exact two-sided binomial sign-test p-value (stdlib math.comb only)."""
    n = wins + losses
    if n <= 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2**n)
    return round(min(1.0, 2.0 * tail), 4)


def load_arena_tasks(tasks_path: Path) -> list[dict[str, Any]]:
    """Load sealed arena evaluation tasks from JSON."""
    data = json.loads(tasks_path.read_text(encoding="utf-8"))
    tasks = data.get("tasks", data) if isinstance(data, dict) else data
    if not isinstance(tasks, list) or not tasks:
        raise ValueError(f"No arena tasks found in {tasks_path}")
    return tasks


def _load_holdout_profile(bundle_dir: Path | None) -> dict[str, Any] | None:
    if bundle_dir is None:
        return None
    hp = bundle_dir / "holdout.json"
    if not hp.is_file():
        return None
    data = json.loads(hp.read_text(encoding="utf-8"))
    prof = data.get("holdout_profile")
    return prof if isinstance(prof, dict) else None


def _score_arm_output(
    text: str,
    *,
    task: dict[str, Any],
    cfg: dict[str, Any] | None,
    priv: dict[str, Any] | None,
    lex: dict[str, Any] | None,
    holdout_profile: dict[str, Any] | None,
) -> dict[str, Any]:
    scene = task.get("scene", "email")
    register = SCENE_TO_REGISTER.get(scene, scene)
    plain_text = scene in ("sms", "email")
    l1_limits = cfg["l1_limits"] if (cfg and cfg["register"] == register) else None

    lint_res = lint_text(
        text,
        plain_text=plain_text,
        register=register,
        l1_limits=l1_limits,
        extra_banned=cfg["extra_banned"] if cfg else None,
        disabled_rules=cfg["disabled_rules"] if cfg else None,
        privacy_terms=priv["blocked_terms"] if priv else None,
        privacy_patterns=priv["blocked_patterns"] if priv else None,
        personal_zero_hit_terms=lex["zero_hit_terms"] if lex else None,
    )
    ref_facts = task.get("reference_facts")
    fact_gate = verify_edit(ref_facts, text) if isinstance(ref_facts, str) and ref_facts.strip() else None
    privacy_safe = not any(d["rule_id"] == "privacy-leak" for d in lint_res["defects"])
    structural_sugs = [s for s in lint_res["suggestions"] if s["rule_id"] != "l1-punctuation-drift"]
    slop_free = not lint_res["defects"] and not structural_sugs
    fact_ok = True if fact_gate is None else bool(fact_gate["ok"])
    dist = (
        cadence_distance(profile_texts([text]), holdout_profile)
        if (holdout_profile and text.strip())
        else None
    )
    return {
        "fact_ok": fact_ok,
        "privacy_safe": privacy_safe,
        "slop_free": slop_free,
        "defect_count": len(lint_res["defects"]),
        "structural_slop_count": len(structural_sugs),
        "cadence_distance": dist,
        "char_len": len(text),
    }


def run_arena(
    tasks_path: Path,
    *,
    bundle_dir: Path | None = None,
    seed: int = 42,
    max_retries: int = 2,
    dry_run: bool = False,
    provider: str = "auto",
    base_url: str | None = None,
    model: str | None = None,
    api_key_env: str | None = None,
    out_dir: Path | None = None,
    caller: Callable[[list[dict[str, str]], dict[str, Any]], str] | None = None,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a 3-arm sealed benchmark comparing bare_llm, generic_humanizer, and replica."""
    tasks = load_arena_tasks(tasks_path)
    byok_cfg = resolve_byok_config(
        bundle_dir=bundle_dir,
        provider=provider,
        base_url=base_url,
        model=model,
        api_key_env=api_key_env,
        require_key=not dry_run and caller is None,
        environ=environ,
    )
    safe_llm = {
        "provider": byok_cfg["provider"],
        "base_url": byok_cfg["base_url"],
        "model": byok_cfg["model"],
        "key_source": byok_cfg["key_source"],
    }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "seed": seed,
            "task_count": len(tasks),
            "arms": list(ARMS),
            "llm": safe_llm,
            "tasks_preview": [
                {"id": t["id"], "scene": t.get("scene", "email"), "instruction": t["instruction"][:80]}
                for t in tasks
            ],
        }

    cfg = load_linter_config(bundle_dir / "replica.toml") if (bundle_dir and (bundle_dir / "replica.toml").exists()) else None
    priv = load_privacy_config(bundle_dir / "privacy.toml") if (bundle_dir and (bundle_dir / "privacy.toml").exists()) else None
    lex = load_personal_lexicon(bundle_dir / "lexicon.json") if (bundle_dir and (bundle_dir / "lexicon.json").exists()) else None
    holdout_prof = _load_holdout_profile(bundle_dir)
    invoke = caller or call_byok_chat

    rng = random.Random(seed)
    per_task: list[dict[str, Any]] = []
    blind_key: dict[str, dict[str, str]] = {}
    ballot_lines = [
        f"# Replica Sealed Blind Evaluation Ballot (seed={seed})",
        "",
        "For each task below, pick the single most natural, accurate, and voice-faithful option (`A`, `B`, or `C`).",
        "Record your picks in a JSON file like `{\"T1\": \"B\", \"T2\": \"A\"}` and run `replica arena score`.",
        "",
    ]

    arm_totals: dict[str, dict[str, Any]] = {
        arm: {
            "tasks": 0,
            "fact_ok": 0,
            "privacy_safe": 0,
            "slop_free": 0,
            "attempts": 0,
            "distances": [],
        }
        for arm in ARMS
    }

    for task in tasks:
        tid = str(task["id"])
        scene = task.get("scene", "email")
        instruction = str(task["instruction"])
        ref_facts = task.get("reference_facts") or ""
        user_prompt = instruction if not ref_facts else f"{instruction}\n\nFacts to include verbatim:\n{ref_facts}"

        outputs: dict[str, str] = {}
        attempts_map: dict[str, int] = {}

        # Arm A: Bare LLM
        bare_msgs = [{"role": "user", "content": user_prompt}]
        outputs["bare_llm"] = invoke(bare_msgs, byok_cfg).strip()
        attempts_map["bare_llm"] = 1

        # Arm B: Generic Humanizer
        hum_msgs = [
            {"role": "system", "content": _GENERIC_HUMANIZER_SYSTEM},
            {"role": "user", "content": user_prompt},
        ]
        outputs["generic_humanizer"] = invoke(hum_msgs, byok_cfg).strip()
        attempts_map["generic_humanizer"] = 1

        # Arm C: Replica 2-stage pipeline
        rep_res = run_byok_pipeline(
            mode="draft",
            instruction=instruction,
            scene=scene,
            bundle_dir=bundle_dir,
            to=str(task.get("to", "")),
            topic=str(task.get("topic", "")),
            source_text=ref_facts or None,
            before_text=ref_facts or None,
            max_retries=max_retries,
            provider=byok_cfg["provider"],
            base_url=byok_cfg["base_url"],
            model=byok_cfg["model"],
            api_key_env=api_key_env,
            caller=invoke,
            environ=environ,
        )
        outputs["replica"] = rep_res["text"]
        attempts_map["replica"] = rep_res["attempts"]

        scores: dict[str, Any] = {}
        for arm in ARMS:
            sc = _score_arm_output(
                outputs[arm],
                task=task,
                cfg=cfg,
                priv=priv,
                lex=lex,
                holdout_profile=holdout_prof,
            )
            sc["attempts"] = attempts_map[arm]
            scores[arm] = sc
            tot = arm_totals[arm]
            tot["tasks"] += 1
            tot["fact_ok"] += int(sc["fact_ok"])
            tot["privacy_safe"] += int(sc["privacy_safe"])
            tot["slop_free"] += int(sc["slop_free"])
            tot["attempts"] += attempts_map[arm]
            if sc["cadence_distance"] is not None:
                tot["distances"].append(sc["cadence_distance"])

        # Deterministic blind shuffle per task
        shuffled = list(ARMS)
        rng.shuffle(shuffled)
        labels = ("A", "B", "C")
        mapping = {lbl: arm for lbl, arm in zip(labels, shuffled)}
        blind_key[tid] = mapping

        ballot_lines.extend([f"## {tid} (`{scene}`)", f"**Task**: {instruction}", ""])
        for lbl in labels:
            arm = mapping[lbl]
            display_txt = outputs[arm] or "[BLOCKED BY PRIVACY GATE]"
            ballot_lines.extend([f"### Option {lbl}", "", display_txt, ""])
        ballot_lines.append("---")
        ballot_lines.append("")

        per_task.append({"id": tid, "scene": scene, "scores": scores})

    summary: dict[str, Any] = {}
    for arm, tot in arm_totals.items():
        n = max(1, tot["tasks"])
        dists = tot["distances"]
        summary[arm] = {
            "tasks": tot["tasks"],
            "fact_retention_rate": round(tot["fact_ok"] / n, 4),
            "privacy_safe_rate": round(tot["privacy_safe"] / n, 4),
            "slop_free_rate": round(tot["slop_free"] / n, 4),
            "avg_attempts": round(tot["attempts"] / n, 2),
            "avg_cadence_distance": round(sum(dists) / len(dists), 3) if dists else None,
        }

    ballot_md = "\n".join(ballot_lines)
    written_files: dict[str, str] = {}
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        ballot_p = out_dir / "blind_ballot.md"
        key_p = out_dir / "blind_key.json"
        rep_p = out_dir / "arena_report.json"
        ballot_p.write_text(ballot_md, encoding="utf-8")
        key_p.write_text(
            json.dumps({"seed": seed, "key": blind_key}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        rep_p.write_text(
            json.dumps({"seed": seed, "llm": safe_llm, "summary": summary, "per_task": per_task}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        written_files = {"ballot": str(ballot_p), "key": str(key_p), "report": str(rep_p)}

    return {
        "ok": True,
        "dry_run": False,
        "seed": seed,
        "task_count": len(tasks),
        "llm": safe_llm,
        "summary": summary,
        "per_task": per_task,
        "blind_key": blind_key,
        "written_files": written_files,
    }


def score_blind_votes(votes: dict[str, str], key_payload: dict[str, Any]) -> dict[str, Any]:
    """Decode blind A/B/C human votes and compute win rates + exact paired sign-test p-values."""
    key_map = key_payload.get("key", key_payload)
    wins = {arm: 0 for arm in ARMS}
    decoded: dict[str, str] = {}
    for tid, choice in votes.items():
        lbl = str(choice).strip().upper()
        task_map = key_map.get(tid)
        if not task_map or lbl not in task_map:
            continue
        winner = task_map[lbl]
        wins[winner] = wins.get(winner, 0) + 1
        decoded[tid] = winner

    total = sum(wins.values())
    win_rates = {arm: round(cnt / total, 4) if total else 0.0 for arm, cnt in wins.items()}
    sign_tests = {
        "replica_vs_bare_llm_p": _exact_two_sided_sign_p(wins["replica"], wins["bare_llm"]),
        "replica_vs_generic_humanizer_p": _exact_two_sided_sign_p(wins["replica"], wins["generic_humanizer"]),
    }
    return {
        "total_votes": total,
        "wins": wins,
        "win_rates": win_rates,
        "sign_tests": sign_tests,
        "decoded": decoded,
    }


def format_arena_markdown(result: dict[str, Any]) -> str:
    """Render a compact Markdown leaderboard for `replica arena`."""
    if result.get("dry_run"):
        llm = result["llm"]
        lines = [
            f"# Replica Arena Dry Run (`{result['task_count']}` sealed tasks · seed={result['seed']})",
            f"- Provider: `{llm['provider']}` | Model: `{llm['model']}` | Arms: `{', '.join(result['arms'])}`",
            "",
        ]
        for t in result["tasks_preview"]:
            lines.append(f"- `{t['id']}` (`{t['scene']}`): {t['instruction']}")
        return "\n".join(lines)

    lines = [
        f"# Replica 3-Arm Sealed Arena Report (`{result['task_count']}` tasks · seed={result['seed']})",
        "",
        "| Arm | Fact Retention | Privacy Safe | Slop-Free | Holdout Cadence Dist (↓) | Avg Attempts |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        s = result["summary"][arm]
        dist_s = f"{s['avg_cadence_distance']:.3f}" if s["avg_cadence_distance"] is not None else "n/a"
        lines.append(
            f"| `{arm}` | `{s['fact_retention_rate']*100:.1f}%` | `{s['privacy_safe_rate']*100:.1f}%` | "
            f"`{s['slop_free_rate']*100:.1f}%` | `{dist_s}` | `{s['avg_attempts']}` |"
        )
    if result.get("written_files"):
        lines.extend(["", f"Blind ballot saved to `{result['written_files']['ballot']}`."])
    return "\n".join(lines)

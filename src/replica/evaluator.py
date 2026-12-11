"""M2 Benchmark & corpus false-positive / recall / fact-gate evaluator (stdlib-only)."""

from __future__ import annotations

import hashlib
import re
import tomllib
from pathlib import Path

from .compiler import split_sealed_holdout
from .linter import lint_text, load_linter_config, load_privacy_config, verify_edit
from .stylometry import cadence_distance, profile_texts


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _strip_frontmatter_and_email_header(text: str) -> str:
    stripped = text
    if stripped.startswith("---\n"):
        m = re.match(r"^---\n[\s\S]*?\n---\n+", stripped)
        if m:
            stripped = stripped[m.end() :]
    m_mail = re.match(
        r"^(?:(?:收件人|主题|发件人|抄送|To|Subject|From|Cc)\s*[:：][^\n]*\n)+\s*---\s*\n+",
        stripped,
        re.IGNORECASE,
    )
    if m_mail:
        stripped = stripped[m_mail.end() :]
    return stripped.strip()


def load_benchmark_manifest(manifest_path: Path) -> dict:
    """Parse a benchmark manifest TOML and verify SHA-256 digests for all fixture files."""
    resolved = manifest_path / "manifest.toml" if manifest_path.is_dir() else manifest_path
    if not resolved.exists():
        raise FileNotFoundError(f"Benchmark manifest not found: {resolved}")

    data = tomllib.loads(resolved.read_text(encoding="utf-8"))
    base_dir = resolved.parent
    checksum_mismatches: list[dict] = []

    def _verify(case_id: str, rel_path: str, expected_sha: str | None) -> None:
        fpath = base_dir / rel_path
        if not fpath.is_file():
            checksum_mismatches.append({"id": case_id, "path": rel_path, "reason": "missing_file"})
            return
        if expected_sha:
            actual = _sha256_file(fpath)
            if actual != expected_sha:
                checksum_mismatches.append(
                    {"id": case_id, "path": rel_path, "reason": "sha256_mismatch", "expected": expected_sha, "actual": actual}
                )

    for case in data.get("human_clean") or []:
        _verify(case["id"], case["path"], case.get("sha256"))
    for case in data.get("ai_slop") or []:
        _verify(case["id"], case["path"], case.get("sha256"))
    for case in data.get("edit_pairs") or []:
        _verify(case["id"], case["before"], case.get("before_sha256"))
        _verify(case["id"], case["after"], case.get("after_sha256"))

    return {
        "manifest_path": str(resolved),
        "base_dir": base_dir,
        "data": data,
        "checksum_mismatches": checksum_mismatches,
    }


def _classify_findings(res: dict) -> tuple[list[dict], list[dict]]:
    structural = list(res["defects"]) + [
        s for s in res["suggestions"] if s["rule_id"] != "l1-punctuation-drift"
    ]
    strict_all = list(res["defects"]) + list(res["suggestions"])
    return structural, strict_all


def evaluate_benchmark(
    manifest_path: Path,
    *,
    max_fp_rate: float = 0.05,
    min_recall: float = 0.90,
) -> dict:
    """Evaluate human false-positive rate, AI-slop recall, and edit-parity accuracy against manifest.toml."""
    loaded = load_benchmark_manifest(manifest_path)
    base_dir: Path = loaded["base_dir"]
    data: dict = loaded["data"]
    checksum_mismatches: list[dict] = loaded["checksum_mismatches"]

    human_cases = data.get("human_clean") or []
    slop_cases = data.get("ai_slop") or []
    edit_cases = data.get("edit_pairs") or []

    by_register: dict[str, dict[str, int]] = {}
    by_source_type: dict[str, dict[str, int]] = {}
    human_fp_cases: list[dict] = []
    structural_fp_count = 0
    strict_fp_count = 0
    texts_by_reg: dict[str, list[str]] = {}
    pre_llm_docs: list[dict] = []

    for case in human_cases:
        fpath = base_dir / case["path"]
        text = fpath.read_text(encoding="utf-8") if fpath.is_file() else ""
        reg = case.get("register", "general")
        src_type = case.get("source_type", "curated_register")
        if text:
            texts_by_reg.setdefault(reg, []).append(text)
            if src_type == "pre_llm_open":
                pre_llm_docs.append({"source": case["id"], "text": text})
        res = lint_text(text, plain_text=bool(case.get("plain_text", False)), register=reg)
        structural, strict_all = _classify_findings(res)

        reg_bucket = by_register.setdefault(reg, {"total": 0, "structural_fp": 0, "strict_fp": 0})
        src_bucket = by_source_type.setdefault(src_type, {"total": 0, "structural_fp": 0, "strict_fp": 0})
        reg_bucket["total"] += 1
        src_bucket["total"] += 1

        if structural:
            structural_fp_count += 1
            reg_bucket["structural_fp"] += 1
            src_bucket["structural_fp"] += 1
            human_fp_cases.append(
                {
                    "id": case["id"],
                    "register": reg,
                    "source_type": src_type,
                    "rules": [f["rule_id"] for f in structural],
                }
            )
        if strict_all:
            strict_fp_count += 1
            reg_bucket["strict_fp"] += 1
            src_bucket["strict_fp"] += 1

    slop_detected = 0
    slop_missed: list[dict] = []
    slop_texts: list[str] = []
    for case in slop_cases:
        fpath = base_dir / case["path"]
        text = fpath.read_text(encoding="utf-8") if fpath.is_file() else ""
        if text:
            slop_texts.append(text)
        res = lint_text(
            text,
            plain_text=bool(case.get("plain_text", False)),
            register=case.get("register", "general"),
            privacy_terms=case.get("privacy_terms"),
            privacy_patterns=case.get("privacy_patterns"),
        )
        found_rules = {f["rule_id"] for f in res["defects"] + res["suggestions"]}
        expected = case["expected_rule"]
        if expected in found_rules:
            slop_detected += 1
        else:
            slop_missed.append({"id": case["id"], "expected_rule": expected, "found": sorted(found_rules)})

    edit_passed = 0
    edit_failed: list[dict] = []
    for case in edit_cases:
        b_path = base_dir / case["before"]
        a_path = base_dir / case["after"]
        b_txt = b_path.read_text(encoding="utf-8") if b_path.is_file() else ""
        a_txt = a_path.read_text(encoding="utf-8") if a_path.is_file() else ""
        ver = verify_edit(b_txt, a_txt)
        if ver["ok"] == bool(case["expected_ok"]):
            edit_passed += 1
        else:
            edit_failed.append({"id": case["id"], "expected_ok": case["expected_ok"], "actual": ver})

    h_total = len(human_cases)
    s_total = len(slop_cases)
    e_total = len(edit_cases)
    structural_fp_rate = round(structural_fp_count / h_total, 4) if h_total else 0.0
    strict_fp_rate = round(strict_fp_count / h_total, 4) if h_total else 0.0
    slop_recall = round(slop_detected / s_total, 4) if s_total else 1.0
    fact_gate_accuracy = round(edit_passed / e_total, 4) if e_total else 1.0

    ok = (
        len(checksum_mismatches) == 0
        and h_total > 0
        and structural_fp_rate <= max_fp_rate
        and slop_recall >= min_recall
        and fact_gate_accuracy == 1.0
    )

    separation: dict[str, float | None] = {}
    if len(pre_llm_docs) >= 5:
        pre_tr, pre_hd = split_sealed_holdout(pre_llm_docs)
        p_pre_tr = profile_texts([d["text"] for d in pre_tr])
        p_pre_hd = profile_texts([d["text"] for d in pre_hd])
        p_pre_all = profile_texts([d["text"] for d in pre_llm_docs])
        separation["pre_llm_intra_holdout_dist"] = cadence_distance(p_pre_tr, p_pre_hd)
        separation["pre_llm_burstiness_b"] = p_pre_all["burstiness_b"]
        separation["pre_llm_calibration_ratio"] = p_pre_all["stance_l3"]["calibration_ratio"]
        if slop_texts:
            p_slop = profile_texts(slop_texts)
            separation["pre_llm_vs_ai_slop_dist"] = cadence_distance(p_pre_all, p_slop)
            separation["ai_slop_burstiness_b"] = p_slop["burstiness_b"]
            separation["ai_slop_calibration_ratio"] = p_slop["stance_l3"]["calibration_ratio"]
    if texts_by_reg.get("email") and texts_by_reg.get("sms"):
        separation["email_vs_sms_cross_register_dist"] = cadence_distance(
            profile_texts(texts_by_reg["email"]),
            profile_texts(texts_by_reg["sms"]),
        )
    if texts_by_reg.get("email") and texts_by_reg.get("notes"):
        separation["email_vs_notes_cross_register_dist"] = cadence_distance(
            profile_texts(texts_by_reg["email"]),
            profile_texts(texts_by_reg["notes"]),
        )

    return {
        "mode": "benchmark",
        "manifest_path": loaded["manifest_path"],
        "name": (data.get("meta") or {}).get("name", "replica-benchmark"),
        "ok": ok,
        "thresholds": {"max_fp_rate": max_fp_rate, "min_recall": min_recall},
        "checksum_mismatches": checksum_mismatches,
        "human_clean": {
            "total": h_total,
            "structural_fp_count": structural_fp_count,
            "structural_fp_rate": structural_fp_rate,
            "strict_fp_count": strict_fp_count,
            "strict_fp_rate": strict_fp_rate,
            "by_register": by_register,
            "by_source_type": by_source_type,
            "fp_cases": human_fp_cases,
        },
        "ai_slop": {
            "total": s_total,
            "detected": slop_detected,
            "recall": slop_recall,
            "missed_cases": slop_missed,
        },
        "edit_pairs": {
            "total": e_total,
            "passed": edit_passed,
            "accuracy": fact_gate_accuracy,
            "failed_cases": edit_failed,
        },
        "separation": separation,
    }


def evaluate_corpus_dir(
    corpus_dir: Path,
    *,
    register: str = "general",
    config_path: Path | None = None,
    plain_text: bool = False,
    max_fp_rate: float = 0.05,
) -> dict:
    """Measure structural and strict false-positive rates over any local .md/.txt corpus folder."""
    if not corpus_dir.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_dir}")

    cfg = load_linter_config(config_path) if config_path else None
    priv = None
    if config_path is not None:
        sibling = config_path.parent / "privacy.toml"
        if sibling.exists():
            priv = load_privacy_config(sibling)

    eff_register = register if config_path is None else (register or cfg["register"])
    files = sorted(
        p for p in corpus_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt"}
    )

    structural_fp = 0
    strict_fp = 0
    fp_files: list[dict] = []

    for fpath in files:
        raw = fpath.read_text(encoding="utf-8", errors="replace")
        body = _strip_frontmatter_and_email_header(raw)
        if not body:
            continue
        res = lint_text(
            body,
            plain_text=plain_text,
            register=eff_register,
            l1_limits=cfg["l1_limits"] if cfg else None,
            extra_banned=cfg["extra_banned"] if cfg else None,
            disabled_rules=cfg["disabled_rules"] if cfg else None,
            privacy_terms=priv["blocked_terms"] if priv else None,
            privacy_patterns=priv["blocked_patterns"] if priv else None,
        )
        structural, strict_all = _classify_findings(res)
        if structural:
            structural_fp += 1
        if strict_all:
            strict_fp += 1
            fp_files.append(
                {
                    "path": str(fpath.relative_to(corpus_dir)),
                    "structural_rules": [f["rule_id"] for f in structural],
                    "all_rules": [f["rule_id"] for f in strict_all],
                }
            )

    total = len(files)
    structural_rate = round(structural_fp / total, 4) if total else 0.0
    strict_rate = round(strict_fp / total, 4) if total else 0.0

    return {
        "mode": "corpus",
        "corpus_dir": str(corpus_dir),
        "register": eff_register,
        "ok": total > 0 and structural_rate <= max_fp_rate,
        "file_count": total,
        "structural_fp_count": structural_fp,
        "structural_fp_rate": structural_rate,
        "strict_fp_count": strict_fp,
        "strict_fp_rate": strict_rate,
        "max_fp_rate": max_fp_rate,
        "fp_files": fp_files,
    }


def format_eval_report(result: dict) -> str:
    """Format benchmark or corpus evaluation output into a concise Markdown report."""
    if result.get("mode") == "corpus":
        lines = [
            f"# Replica Corpus Evaluation (`{result['corpus_dir']}`)",
            "",
            f"- **Status**: `{'PASS' if result['ok'] else 'FAIL'}` (register=`{result['register']}`, files=`{result['file_count']}`)",
            f"- **Structural FP rate**: `{result['structural_fp_rate']:.1%}` (`{result['structural_fp_count']}/{result['file_count']}`, limit `<= {result['max_fp_rate']:.1%}`)",
            f"- **Strict FP rate (incl. L1 drift)**: `{result['strict_fp_rate']:.1%}` (`{result['strict_fp_count']}/{result['file_count']}`)",
        ]
        if result["fp_files"]:
            lines.extend(["", "## Flagged Files", ""])
            for item in result["fp_files"]:
                lines.append(f"- `{item['path']}` -> {item['all_rules']}")
        return "\n".join(lines)

    hc = result["human_clean"]
    sl = result["ai_slop"]
    ep = result["edit_pairs"]
    lines = [
        f"# Replica Benchmark Report (`{result['name']}`)",
        "",
        f"- **Overall**: `{'PASS' if result['ok'] else 'FAIL'}` | **SHA-256 Mismatches**: `{len(result['checksum_mismatches'])}`",
        f"- **Human Clean Structural FP**: `{hc['structural_fp_rate']:.1%}` (`{hc['structural_fp_count']}/{hc['total']}`, limit `<= {result['thresholds']['max_fp_rate']:.1%}`)",
        f"- **Human Clean Strict FP (incl. uncalibrated L1)**: `{hc['strict_fp_rate']:.1%}` (`{hc['strict_fp_count']}/{hc['total']}`)",
        f"- **AI Slop & Leak Recall**: `{sl['recall']:.1%}` (`{sl['detected']}/{sl['total']}`, target `>= {result['thresholds']['min_recall']:.1%}`)",
        f"- **Edit Parity Fact Gate**: `{ep['accuracy']:.1%}` (`{ep['passed']}/{ep['total']}`)",
        "",
        "## Human Suite Breakdown by Source & Register",
        "",
    ]
    for stype, counts in sorted(hc["by_source_type"].items()):
        lines.append(
            f"- Source `{stype}`: `{counts['total']}` cases | structural FP `{counts['structural_fp']}` | strict FP `{counts['strict_fp']}`"
        )
    for reg, counts in sorted(hc["by_register"].items()):
        lines.append(
            f"- Register `{reg}`: `{counts['total']}` cases | structural FP `{counts['structural_fp']}` | strict FP `{counts['strict_fp']}`"
        )

    sep = result.get("separation") or {}
    if sep:
        lines.extend(["", "## Reproducible Public Stylometric Separation (`benchmarks/`)", ""])
        if "pre_llm_intra_holdout_dist" in sep:
            lines.append(
                f"- **Pre-2022 Open-Source Train vs Holdout (`d`)**: `{sep['pre_llm_intra_holdout_dist']}` (burstiness `{sep.get('pre_llm_burstiness_b')}`, calibration `{sep.get('pre_llm_calibration_ratio')}`)"
            )
        if "pre_llm_vs_ai_slop_dist" in sep:
            lines.append(
                f"- **Pre-2022 Open-Source vs AI Slop Suite (`d`)**: `{sep['pre_llm_vs_ai_slop_dist']}` (AI burstiness `{sep.get('ai_slop_burstiness_b')}`, calibration `{sep.get('ai_slop_calibration_ratio')}`)"
            )
        if "email_vs_sms_cross_register_dist" in sep:
            lines.append(
                f"- **Cross-Register Email vs SMS (`d`)**: `{sep['email_vs_sms_cross_register_dist']}` | **Email vs Notes (`d`)**: `{sep.get('email_vs_notes_cross_register_dist')}`"
            )

    if hc["fp_cases"]:
        lines.extend(["", "## Structural False Positives", ""])
        for fp in hc["fp_cases"]:
            lines.append(f"- `{fp['id']}` (`{fp['register']}`): {fp['rules']}")
    if sl["missed_cases"]:
        lines.extend(["", "## Missed AI Slop Cases", ""])
        for m in sl["missed_cases"]:
            lines.append(f"- `{m['id']}` (expected `{m['expected_rule']}`, found `{m['found']}`)")
    if ep["failed_cases"]:
        lines.extend(["", "## Failed Edit-Parity Cases", ""])
        for f in ep["failed_cases"]:
            lines.append(f"- `{f['id']}` (expected_ok=`{f['expected_ok']}`): `{f['actual']}`")
    if result["checksum_mismatches"]:
        lines.extend(["", "## Checksum Mismatches", ""])
        for mm in result["checksum_mismatches"]:
            lines.append(f"- `{mm['id']}` ({mm['path']}): `{mm['reason']}`")
    return "\n".join(lines)

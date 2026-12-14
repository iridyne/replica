"""Readiness diagnostics & sealed-holdout self-test for `.replica/` bundles (stdlib-only).

Combines a deterministic Train -> Unseen Holdout generalization check (D3) with an inspectable
engineering readiness rubric (D1/D2/D4/D5) to report per-scene grounding coverage, explicit
blind spots, and the lowest-friction next actions.
"""

from __future__ import annotations

import json
import math
import re
import tomllib
from pathlib import Path
from typing import Any

from .critique import load_critiques
from .linter import load_personal_lexicon, load_privacy_config
from .media import OUTPUT_SCENE_SPECS
from .observer import summarize_ledger
from .stylometry import cadence_distance

_STARTER_IDENTITY_MARKERS = (
    "Describe your primary role, craft, or public focus",
    "Core stack, domain expertise, and verified public links",
)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _evaluate_holdout_fidelity(holdout_data: dict[str, Any] | None) -> dict[str, Any]:
    """Measure how faithfully the training voice fingerprint generalizes to sealed unseen holdout docs."""
    if not holdout_data or not holdout_data.get("active"):
        return {
            "measured": False,
            "score_25": 0.0,
            "holdout_doc_count": 0,
            "cadence_distance": None,
            "l2_opening_match": None,
            "l2_closing_match": None,
            "l3_connector_overlap": None,
            "l3_calibration_drift": None,
        }

    tr = holdout_data.get("train_profile")
    hd = holdout_data.get("holdout_profile")
    hd_count = int(holdout_data.get("holdout_doc_count", 0))
    if not isinstance(tr, dict) or not isinstance(hd, dict) or hd_count <= 0:
        return {
            "measured": False,
            "score_25": 0.0,
            "holdout_doc_count": hd_count,
            "cadence_distance": None,
            "l2_opening_match": None,
            "l2_closing_match": None,
            "l3_connector_overlap": None,
            "l3_calibration_drift": None,
        }

    dist = cadence_distance(tr, hd)
    cadence_pts = 12.0 * _clamp(1.0 - dist / 0.35, 0.0, 1.0)

    tr_l2 = tr.get("discourse_l2") or {}
    hd_l2 = hd.get("discourse_l2") or {}
    open_match = bool(tr_l2.get("dominant_opening") == hd_l2.get("dominant_opening"))
    close_match = bool(tr_l2.get("dominant_closing") == hd_l2.get("dominant_closing"))
    l2_pts = (2.5 if open_match else 0.0) + (2.5 if close_match else 0.0)

    tr_l3 = tr.get("stance_l3") or {}
    hd_l3 = hd.get("stance_l3") or {}
    tr_conns = [c["term"] for c in (tr_l3.get("signature_connectors") or [])[:5]]
    hd_conns = [c["term"] for c in (hd_l3.get("signature_connectors") or [])[:5]]
    if tr_conns and hd_conns:
        denom = max(1, min(len(tr_conns), len(hd_conns)))
        overlap = round(len(set(tr_conns) & set(hd_conns)) / denom, 3)
        l3_pts = 8.0 * overlap
    else:
        overlap = None
        l3_pts = 4.0 if (not tr_conns and not hd_conns) else 2.0

    tr_cal = tr_l3.get("calibration_ratio")
    hd_cal = hd_l3.get("calibration_ratio")
    cal_drift = (
        round(abs(float(tr_cal) - float(hd_cal)), 3)
        if isinstance(tr_cal, (int, float)) and isinstance(hd_cal, (int, float))
        else None
    )

    total = round(_clamp(cadence_pts + l2_pts + l3_pts, 0.0, 25.0), 1)
    return {
        "measured": True,
        "score_25": total,
        "holdout_doc_count": hd_count,
        "cadence_distance": dist,
        "l2_opening_match": open_match,
        "l2_closing_match": close_match,
        "l3_connector_overlap": overlap,
        "l3_calibration_drift": cal_drift,
    }


def _parse_voice_card_inventory(card_text: str) -> dict[str, Any]:
    """Inspect exemplar counts by trust tier and L3 distillation status from voice-card.md."""
    tier_counts = {1: 0, 2: 0, 3: 0}
    reg_counts: dict[str, int] = {}
    exemplar_total = 0
    for line in card_text.splitlines():
        if not line.startswith("### E"):
            continue
        exemplar_total += 1
        m_tier = re.search(r"Tier\s+(\d)", line)
        if m_tier:
            t = int(m_tier.group(1))
            tier_counts[t] = tier_counts.get(t, 0) + 1
        else:
            if "(`notes`" in line:
                tier_counts[3] += 1
            elif "(`email`" in line:
                tier_counts[1] += 1
            else:
                tier_counts[2] += 1
        m_reg = re.search(r"\(`([a-zA-Z0-9_-]+)`", line)
        if m_reg:
            r = m_reg.group(1)
            reg_counts[r] = reg_counts.get(r, 0) + 1

    has_l3_distill = bool(re.search(r"^##\s+4\.\s+L3\b", card_text, flags=re.MULTILINE))
    has_skew_notice = "Register-Skew Notice" in card_text
    return {
        "exemplar_total": exemplar_total,
        "exemplar_tiers": tier_counts,
        "exemplar_registers": reg_counts,
        "has_l3_distill": has_l3_distill,
        "has_skew_notice": has_skew_notice,
    }


def diagnose_bundle_readiness(
    bundle_dir: Path,
    *,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Compute Replica's epistemic self-awareness scorecard, per-scene readiness, and blind spots."""
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    toml_path = bundle_dir / "replica.toml"
    card_path = bundle_dir / "voice-card.md"
    lex_path = bundle_dir / "lexicon.json"
    holdout_path = bundle_dir / "holdout.json"
    priv_path = bundle_dir / "privacy.toml"
    id_path = bundle_dir / "identity.md"

    meta: dict[str, Any] = {}
    if toml_path.is_file():
        toml_data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        meta = dict(toml_data.get("meta") or {})

    card_text = card_path.read_text(encoding="utf-8") if card_path.is_file() else ""
    card_inv = _parse_voice_card_inventory(card_text)

    lex = load_personal_lexicon(lex_path) if lex_path.is_file() else {
        "active": False,
        "corpus_non_ws_chars": 0,
        "min_corpus_chars": 5000,
        "zero_hit_terms": [],
    }
    holdout_raw = json.loads(holdout_path.read_text(encoding="utf-8")) if holdout_path.is_file() else None
    holdout_eval = _evaluate_holdout_fidelity(holdout_raw)

    priv = load_privacy_config(priv_path) if priv_path.is_file() else {
        "blocked_terms": [],
        "blocked_patterns": [],
    }
    id_text = id_path.read_text(encoding="utf-8") if id_path.is_file() else ""
    id_customized = bool(id_text.strip()) and not any(m in id_text for m in _STARTER_IDENTITY_MARKERS)

    critiques = load_critiques(bundle_dir)
    crit_cats = {"voice": 0, "structure": 0, "substance": 0}
    crit_scenes: dict[str, int] = {}
    layer0_critiques = 0
    for c in critiques:
        cat = str(c.get("category", "voice"))
        if cat in ("taste", "layer0_grammar", "layer0_calque"):
            layer0_critiques += 1
            mapped = "voice" if cat in ("taste", "layer0_calque") else "structure"
            crit_cats[mapped] = crit_cats.get(mapped, 0) + 1
        else:
            crit_cats[cat] = crit_cats.get(cat, 0) + 1
        sc = str(c.get("scene", "all"))
        crit_scenes[sc] = crit_scenes.get(sc, 0) + 1

    obs_pairs = 0
    candidate_ledger = ledger_path or (bundle_dir / "edits.jsonl")
    if candidate_ledger.is_file():
        obs_pairs = int(summarize_ledger(candidate_ledger).get("finals", 0))

    notes_docs = int(meta.get("notes_docs", 0))
    email_docs = int(meta.get("email_docs", 0))
    general_docs = int(meta.get("general_docs", 0))
    sms_docs = int(meta.get("sms_docs", 0))
    doc_count = int(meta.get("doc_count", notes_docs + email_docs + general_docs + sms_docs))
    medium_counts = dict((holdout_raw or {}).get("medium_counts") or {})

    # --- 5 Epistemic Dimensions (total 0..100) ---
    # D1: Corpus & Medium Coverage (0..25)
    # Informal notes alone cap at 10/25; Tier-1/2 curated prose unlocks the remaining 15/25.
    notes_pts = 10.0 * _clamp(notes_docs / 30.0, 0.0, 1.0)
    curated_n = email_docs + general_docs + card_inv["exemplar_tiers"].get(1, 0)
    curated_pts = 15.0 * _clamp(curated_n / 15.0, 0.0, 1.0)
    d1_corpus = round(_clamp(notes_pts + curated_pts, 0.0, 25.0), 1)

    # D2: Lexical Grounding (0..20)
    chars = int(lex.get("corpus_non_ws_chars", 0))
    if not lex.get("active") or chars < 5000:
        d2_lexicon = round(8.0 * _clamp(chars / 5000.0, 0.0, 1.0), 1)
    else:
        # Smooth log saturation from 5k (12 pts) to 50k+ (20 pts)
        log_gain = math.log10(max(1.0, chars / 5000.0)) / math.log10(10.0)
        d2_lexicon = round(_clamp(12.0 + 8.0 * log_gain, 12.0, 20.0), 1)

    # D3: Holdout Generalization Fidelity (0..25)
    d3_holdout = float(holdout_eval["score_25"])

    # D4: Critique & L3 Distillation Loop (0..15)
    cat_diversity = sum(1 for v in crit_cats.values() if v > 0)
    crit_count_pts = 6.0 * _clamp(len(critiques) / 5.0, 0.0, 1.0)
    crit_div_pts = 3.0 * (cat_diversity / 3.0)
    distill_pts = 4.0 if card_inv["has_l3_distill"] else 0.0
    obs_pts = 2.0 * _clamp(obs_pairs / 5.0, 0.0, 1.0)
    d4_feedback = round(_clamp(crit_count_pts + crit_div_pts + distill_pts + obs_pts, 0.0, 15.0), 1)

    # D5: Guardrail & Identity Grounding (0..15)
    priv_active = bool(priv.get("blocked_terms") or priv.get("blocked_patterns"))
    d5_guardrails = round(
        (5.0 if id_customized else 0.0)
        + (5.0 if priv_active else 0.0)
        + (5.0 if (toml_path.is_file() and card_inv["exemplar_total"] >= 2) else (2.5 if card_inv["exemplar_total"] >= 1 else 0.0)),
        1,
    )

    overall_score = round(d1_corpus + d2_lexicon + d3_holdout + d4_feedback + d5_guardrails, 1)
    if overall_score >= 80.0:
        maturity_band = "HIGH_CONFIDENCE"
    elif overall_score >= 55.0:
        maturity_band = "WORKING_CALIBRATED"
    elif overall_score >= 30.0:
        maturity_band = "EARLY_BOOTSTRAP"
    else:
        maturity_band = "COLD_START"

    # --- Per-Scene Readiness Matrix (honest epistemic coverage per output scene) ---
    tier12_ex = card_inv["exemplar_tiers"].get(1, 0) + card_inv["exemplar_tiers"].get(2, 0)
    tier3_ex = card_inv["exemplar_tiers"].get(3, 0)
    lex_ratio = 1.0 if lex.get("active") else _clamp(chars / 5000.0, 0.0, 0.5)
    holdout_ratio = _clamp(d3_holdout / 25.0, 0.0, 1.0)

    scene_readiness: dict[str, dict[str, Any]] = {}
    for sc_name in ("notes", "general", "email", "outreach", "resume", "sms", "speech"):
        spec = OUTPUT_SCENE_SPECS[sc_name]
        sc_crits = len(load_critiques(bundle_dir, scene=sc_name))
        if sc_name == "notes":
            sample_cov = _clamp(notes_docs / 30.0, 0.0, 1.0)
            ex_cov = _clamp((tier3_ex + tier12_ex) / 3.0, 0.0, 1.0)
            raw_pct = 100.0 * (0.45 * sample_cov + 0.25 * lex_ratio + 0.20 * holdout_ratio + 0.10 * ex_cov)
            note_msg = (
                f"{notes_docs} notes indexed"
                if notes_docs
                else "0 informal notes indexed"
            )
        elif sc_name == "general":
            sample_cov = _clamp((general_docs + 0.25 * email_docs) / 10.0, 0.0, 1.0)
            ex_cov = _clamp(tier12_ex / 3.0, 0.0, 1.0)
            raw_pct = 100.0 * (0.45 * sample_cov + 0.20 * ex_cov + 0.15 * lex_ratio + 0.20 * holdout_ratio)
            note_msg = f"{general_docs} deliberate docs, {tier12_ex} Tier-1/2 exemplars"
        elif sc_name in ("email", "outreach", "resume"):
            sample_cov = _clamp(email_docs / 12.0, 0.0, 1.0)
            ex_cov = _clamp(tier12_ex / 3.0, 0.0, 1.0)
            crit_cov = _clamp(sc_crits / 3.0, 0.0, 1.0)
            guard_cov = (0.5 if id_customized else 0.0) + (0.5 if priv_active else 0.0)
            # High-stakes outreach/resume demand stronger critiques & identity anchors
            if sc_name == "resume":
                raw_pct = 100.0 * (0.20 * sample_cov + 0.20 * ex_cov + 0.25 * crit_cov + 0.20 * guard_cov + 0.15 * lex_ratio)
            elif sc_name == "outreach":
                raw_pct = 100.0 * (0.25 * sample_cov + 0.25 * ex_cov + 0.20 * crit_cov + 0.15 * guard_cov + 0.15 * lex_ratio)
            else:
                raw_pct = 100.0 * (0.30 * sample_cov + 0.25 * ex_cov + 0.15 * crit_cov + 0.15 * holdout_ratio + 0.15 * lex_ratio)
            note_msg = f"{email_docs} emails, {tier12_ex} Tier-1/2 exemplars, {sc_crits} active critiques"
        elif sc_name == "sms":
            sample_cov = _clamp(sms_docs / 20.0, 0.0, 1.0)
            sms_ex = card_inv["exemplar_registers"].get("sms", 0)
            ex_cov = _clamp((sms_ex + tier3_ex) / 3.0, 0.0, 1.0)
            crit_cov = _clamp(sc_crits / 2.0, 0.0, 1.0)
            raw_pct = 100.0 * (0.45 * sample_cov + 0.20 * lex_ratio + 0.15 * ex_cov + 0.20 * crit_cov)
            note_msg = (
                f"{sms_docs} chat msgs indexed, {sc_crits} scene critiques"
                if sms_docs
                else f"{sc_crits} scene critiques; dedicated sms/chat exports not yet indexed"
            )
        else:
            # speech
            ex_cov = _clamp((tier12_ex + tier3_ex) / 3.0, 0.0, 1.0)
            crit_cov = _clamp(sc_crits / 2.0, 0.0, 1.0)
            raw_pct = 100.0 * (0.20 * lex_ratio + 0.15 * ex_cov + 0.25 * crit_cov)
            note_msg = f"{sc_crits} scene critiques; dedicated {sc_name} samples not yet indexed"

        pct = round(_clamp(raw_pct, 0.0, 100.0), 1)
        band = "READY" if pct >= 70.0 else ("PARTIAL" if pct >= 40.0 else "COLD_START")
        scene_readiness[sc_name] = {
            "readiness_pct": pct,
            "status": band,
            "casualness": spec["casualness"],
            "allowed_exemplar_tiers": list(spec["allowed_exemplar_tiers"]),
            "evidence": note_msg,
        }

    # --- Explicit Epistemic Blind Spots & Highest-Info-Gain Next Actions ---
    blind_spots: list[str] = []
    next_actions: list[str] = []

    if not holdout_eval["measured"]:
        blind_spots.append("Sealed holdout generalization is UNMEASURED (holdout.json missing or lacks train/holdout profiles).")
        next_actions.append("Re-run `replica init <corpus> --out <bundle> --bundle` on >=5 documents to enable 20% sealed holdout self-testing.")
    elif holdout_eval["cadence_distance"] is not None and holdout_eval["cadence_distance"] > 0.20:
        blind_spots.append(
            f"High Train->Holdout cadence drift ({holdout_eval['cadence_distance']}); mixed registers or small sample size."
        )
        next_actions.append("Separate informal notes from formal outbound emails or add more samples in the target register.")

    if email_docs < 10 and card_inv["exemplar_tiers"].get(1, 0) < 3:
        blind_spots.append(f"Thin Tier-1 outbound corpus ({email_docs} emails indexed); formal outreach/resume cadence has limited direct grounding.")
        next_actions.append("Export 10-20 human-sent `.eml` or `.md` outbound emails into your corpus and re-compile for Tier-1 grounding.")

    if not lex.get("active"):
        blind_spots.append(f"Personal zero-hit lexicon INACTIVE ({chars} < 5,000 chars); Log-Odds Surprisal falls back to generic prior.")
        next_actions.append("Add more authentic writing (notes, docs, or sent emails >=5,000 chars) to activate personalized Log-Odds Surprisal.")

    if not card_inv["has_l3_distill"]:
        blind_spots.append("L3 Cognitive & Decision Delta (`## 4. L3 ...`) not yet distilled into voice-card.md.")
        next_actions.append("Run `replica distill --bundle <dir>` and append 4-6 transferable decision rules to `voice-card.md`.")

    missing_cats = [cat for cat, cnt in crit_cats.items() if cnt == 0]
    if missing_cats:
        blind_spots.append(f"Critique ledger has 0 precedents for categories: {', '.join(missing_cats)}.")
        next_actions.append("Run `replica learn --from-sessions <dir> --apply` or log live draft rejections via `replica critique add`.")

    if not id_customized:
        blind_spots.append("`identity.md` still contains default starter placeholders.")
        next_actions.append("Fill in your verified public/work anchors in `identity.md` (keep secrets under `<!-- visibility: private -->`).")

    if not priv_active:
        blind_spots.append("`privacy.toml` has 0 blocked terms/patterns; fail-closed outbound privacy gate is idle.")
        next_actions.append("Add internal employer/client/codename strings to `privacy.toml` under `blocked_terms`.")

    return {
        "bundle": str(bundle_dir),
        "overall_readiness_pct": overall_score,
        "maturity_band": maturity_band,
        "dimensions": {
            "corpus_medium_coverage_25": d1_corpus,
            "lexical_grounding_20": d2_lexicon,
            "holdout_generalization_25": d3_holdout,
            "critique_distill_loop_15": d4_feedback,
            "guardrail_identity_15": d5_guardrails,
        },
        "inventory": {
            "doc_count": doc_count,
            "notes_docs": notes_docs,
            "email_docs": email_docs,
            "general_docs": general_docs,
            "sms_docs": sms_docs,
            "medium_counts": medium_counts,
            "lexicon_active": bool(lex.get("active")),
            "lexicon_chars": chars,
            "lexicon_zero_hit_count": len(lex.get("zero_hit_terms") or []),
            "exemplars": card_inv,
            "critiques_total": len(critiques),
            "critiques_by_category": crit_cats,
            "layer0_taste_critiques": layer0_critiques,
            "normative_principles_active": (bundle_dir / "normative_principles.json").is_file(),
            "corpus_hygiene": (holdout_raw or {}).get("corpus_hygiene"),
            "observer_final_pairs": obs_pairs,
            "identity_customized": id_customized,
            "privacy_gate_active": priv_active,
        },
        "holdout_fidelity": holdout_eval,
        "scene_readiness": scene_readiness,
        "blind_spots": blind_spots,
        "next_actions": next_actions[:4],
    }


def format_status_markdown(report: dict[str, Any]) -> str:
    """Render Replica's self-awareness diagnostic report as crisp Markdown."""
    dims = report["dimensions"]
    inv = report["inventory"]
    hf = report["holdout_fidelity"]
    lines = [
        f"# Replica Readiness Diagnostics & Holdout Self-Test (`{report['overall_readiness_pct']}% · {report['maturity_band']}`)",
        "",
        f"> Bundle: `{report['bundle']}`",
        "",
        "## 1. Five-Dimension Diagnostic Rubric (0–100, Inspectable Heuristic + Holdout Self-Test)",
        "",
        f"- **Corpus & Medium Coverage**: `{dims['corpus_medium_coverage_25']} / 25` (`notes={inv['notes_docs']}`, `email={inv['email_docs']}`, `general={inv['general_docs']}`, `sms={inv['sms_docs']}`)",
        f"- **Lexical Grounding (`lexicon.json`)**: `{dims['lexical_grounding_20']} / 20` (`active={inv['lexicon_active']}`, `{inv['lexicon_chars']}` chars, `{inv['lexicon_zero_hit_count']}` zero-hit discriminators)",
        f"- **Sealed Holdout Generalization**: `{dims['holdout_generalization_25']} / 25` (`measured={hf['measured']}`, holdout docs=`{hf['holdout_doc_count']}`)",
        f"- **Critique & L3 Distill Loop**: `{dims['critique_distill_loop_15']} / 15` (critiques=`{inv['critiques_total']}` {inv['critiques_by_category']}, L3 distill=`{inv['exemplars']['has_l3_distill']}`, edit pairs=`{inv['observer_final_pairs']}`)",
        f"- **Guardrails & Identity**: `{dims['guardrail_identity_15']} / 15` (identity customized=`{inv['identity_customized']}`, privacy gate=`{inv['privacy_gate_active']}`, exemplars=`{inv['exemplars']['exemplar_total']}`)",
    ]
    if hf["measured"]:
        lines.extend(
            [
                "",
                "## 2. Sealed Holdout Self-Test (Train -> Unseen Holdout)",
                "",
                f"- **L1 Cadence Distance (lower is tighter)**: `{hf['cadence_distance']}`",
                f"- **L2 Structure Match**: opening=`{hf['l2_opening_match']}` | closing=`{hf['l2_closing_match']}`",
                f"- **L3 Top-5 Connector Overlap**: `{hf['l3_connector_overlap']}` | **Calibration Drift**: `{hf['l3_calibration_drift']}`",
            ]
        )

    lines.extend(["", "## 3. Per-Scene Readiness Matrix", ""])
    lines.append("| Scene | Casualness | Allowed Tiers | Readiness | Status | Grounding Evidence |")
    lines.append("|---|---:|---|---:|---|---|")
    for sc_name, info in report["scene_readiness"].items():
        lines.append(
            f"| `{sc_name}` | `{info['casualness']:.2f}` | `{info['allowed_exemplar_tiers']}` | `{info['readiness_pct']}%` | `{info['status']}` | {info['evidence']} |"
        )

    lines.extend(["", "## 4. Explicit Blind Spots (What Replica Does NOT Know Yet)", ""])
    if report["blind_spots"]:
        for bs in report["blind_spots"]:
            lines.append(f"- {bs}")
    else:
        lines.append("- No major structural blind spots detected.")

    lines.extend(["", "## 5. Highest-Information-Gain Next Actions (Lowest Human Friction)", ""])
    if report["next_actions"]:
        for idx, act in enumerate(report["next_actions"], 1):
            lines.append(f"{idx}. {act}")
    else:
        lines.append("1. Continue real high-stakes dogfooding and track First-Pass Accept Rate via `replica arena`.")

    return "\n".join(lines)

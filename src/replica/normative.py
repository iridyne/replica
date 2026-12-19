"""Replica v0.5 Normative Quality Induction ('Is-It-Good') & Matched-Fact Counterfeit Benchmark (stdlib-only).

Bridges Replica's 1D personal voice & anti-slop filter ('Is-It-Me') with a 2D Doubly-Contrastive
Normative Quality model ('Is-It-Good'):

    G(x | z) = log(P+(x | z) / P_wild(x | z)) - lambda * log(P_LLM(x | z) / P+(x | z))

Empirically calibrated on 40 four-stratum wild GitHub & pre-2023 specimens (Phase 1) and evaluated
on 20 de-branded matched-fact pairs (Phase 2) spanning:
  1. Standard LLM polish counterfeits (buzzword + XYZ symmetry)
  2. Adversarial faux-rigor & metric-wall counterfeits (zero obvious buzzwords; 12-word conceptual
     colon shells, inline '->' chains, SHA-256 / exit-code badge flexing, and bold-metric overload).

Note on refuted feature (Phase 1 empirical falsification):
  Raw clause-length coefficient of variation ('clause_cv') achieved ROC-AUC = 0.375 (< 0.50) on
  technical resumes because arrow-chain dumps mix 1-word fragments with 40-word parentheticals,
  artificially inflating variance above calm senior human prose. It is intentionally excluded from G(x).
"""

from __future__ import annotations

import json
import math
import random
import re
import statistics
from pathlib import Path
from typing import Any, Callable

from .information import compute_personal_log_odds, score_information_taste
from .linter import detect_layer0_issues, mask_quoted_specimens

CONCEPTUAL_SHELLS_ZH: tuple[str, ...] = (
    "赋能", "底座", "全链路", "闭环", "治理", "范式", "体系", "规模化", "抓手",
    "组合拳", "提效", "熵增", "下沉", "兜底", "沉淀", "收口", "中台", "矩阵", "生态位",
    "心智", "护城河", "多维度", "全方位", "深层次", "重塑", "引领",
)

CONCEPTUAL_SHELLS_EN: tuple[str, ...] = (
    "synergy", "synergies", "paradigm", "paradigms", "spearheaded", "leveraging",
    "cutting-edge", "end-to-end", "holistic", "ecosystem",
    "transformative", "mission-critical", "best-in-class", "seamless",
    "seamlessly", "empowered", "empowering", "revolutionized",
)

_FAUX_RIGOR_RES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("inline_arrow_chain", re.compile(r"→|->|⇒")),
    ("low_barrier_hash_flex", re.compile(r"\bSHA-?256\b", re.IGNORECASE)),
    ("unit_test_count_flex", re.compile(r"\b\d+\+?\s*(?:unit\s+tests?|项单测|个单测)\b", re.IGNORECASE)),
    ("dense_dunhao_stack", re.compile(r"(?:[^，。；\n]+、){3,}[^，。；\n]+")),
    ("dense_slash_stack", re.compile(r"(?:[A-Za-z0-9\u4e00-\u9fff_-]+\s*/\s*){3,}[A-Za-z0-9\u4e00-\u9fff_-]+")),
    ("decimal_zero_false_precision", re.compile(r"\b(?:100|0)\.0%")),
)

_METRIC_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:%|倍|x|×|万\+|k\+|K\+|M\+|B\+|ms|s|秒|小时|分钟|份|场|条|个|项|\+★|stars?))"
    r"|(?:\$\d+(?:\.\d+)?[KMB]?)"
    r"|(?:\b\d{1,3}(?:,\d{3})+\b)",
    re.IGNORECASE,
)
_BOLD_RE = re.compile(r"\*\*[^*\n]+\*\*|\*[^*\n]+\*")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_WORD_EN_RE = re.compile(r"[A-Za-z0-9_'-]+")


def cjk_equiv_units(text: str) -> float:
    """Cross-lingual length unit: 1 CJK character = 1.0 unit; 1 English word = 1.8 units."""
    cjk = len(_CJK_RE.findall(text))
    non_cjk = _CJK_RE.sub(" ", text)
    en_words = len(_WORD_EN_RE.findall(non_cjk))
    return max(1.0, cjk + 1.8 * en_words)


_STYLED_COLON_HEADER_RE = re.compile(
    r"^\s*(?:[-•●]\s*)?(?:\*{1,2}([^*\n]{1,96})[：:]\*{1,2}|\*{1,2}([^*\n]{1,96})\*{1,2}\s*[：:])"
)


def _colon_header_excess_units(item_line: str) -> float:
    """Only flag explicitly emphasized/styled multi-noun colon shells, not plain Chinese topic clauses."""
    m = _STYLED_COLON_HEADER_RE.match(item_line)
    if not m:
        return 0.0
    hdr = re.sub(r"[*`#]", "", (m.group(1) or m.group(2) or "")).strip()
    return max(0.0, cjk_equiv_units(hdr) - 8.0)


def exact_two_sided_sign_p(wins: int, losses: int) -> float:
    """Exact two-sided binomial sign-test p-value (stdlib math.comb only)."""
    n = wins + losses
    if n <= 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2**n)
    return round(min(1.0, 2.0 * tail), 6)


def extract_normative_features(
    text: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
) -> dict[str, Any]:
    """Extract inspectable 2D normative quality features for an artifact or bullet set."""
    items = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not items:
        items = [""]
    units = cjk_equiv_units(text)

    metrics = _METRIC_RE.findall(text)
    metric_density = len(metrics) * 100.0 / units
    metrics_per_item = len(metrics) / len(items)

    bold_spans = _BOLD_RE.findall(text)
    bold_per_item = len(bold_spans) / len(items)

    colon_excess = statistics.mean(_colon_header_excess_units(it) for it in items)

    # Mask quoted specimens (“...”, 「...」, 『...』, "...") so citing bad examples
    # is not penalized, while keeping backtick code visible for faux-rigor checks.
    quote_masked = mask_quoted_specimens(text)
    low = quote_masked.lower()
    shell_terms_found: list[str] = []
    shell_hits = 0
    for w in CONCEPTUAL_SHELLS_ZH:
        c = quote_masked.count(w)
        if c:
            shell_hits += c
            shell_terms_found.append(w)
    for w in CONCEPTUAL_SHELLS_EN:
        c = len(re.findall(rf"\b{re.escape(w)}\b", low))
        if c:
            shell_hits += c
            shell_terms_found.append(w)
    shell_rate = shell_hits * 100.0 / units
    shells_per_item = shell_hits / len(items)

    faux_triggers: dict[str, int] = {}
    faux_hits = 0
    for name, pat in _FAUX_RIGOR_RES:
        c = len(pat.findall(quote_masked))
        if c:
            faux_hits += c
            faux_triggers[name] = c
    faux_rate = faux_hits * 100.0 / units
    faux_per_item = faux_hits / len(items)

    avg_item_units = statistics.mean(cjk_equiv_units(it) for it in items)

    layer0_raw = detect_layer0_issues(text)
    layer0_triggers: dict[str, int] = {}
    for hit in layer0_raw:
        rid = hit["rule_id"]
        layer0_triggers[rid] = layer0_triggers.get(rid, 0) + 1
    layer0_hits = len(layer0_raw)
    layer0_per_item = layer0_hits / len(items)

    plain = re.sub(r"[*`]", "", text)
    lo = compute_personal_log_odds(
        plain,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
    )
    surprisal = float(lo["foreign_surprisal_bits_per_100c"])

    return {
        "item_count": len(items),
        "total_units": round(units, 2),
        "avg_item_units": round(avg_item_units, 2),
        "metric_count": len(metrics),
        "metrics_per_item": round(metrics_per_item, 3),
        "metric_density_per_100u": round(metric_density, 3),
        "bold_per_item": round(bold_per_item, 3),
        "colon_header_excess_units": round(colon_excess, 3),
        "conceptual_shell_hits": shell_hits,
        "conceptual_shells_per_item": round(shells_per_item, 3),
        "conceptual_shell_rate_per_100u": round(shell_rate, 3),
        "conceptual_shells_found": shell_terms_found,
        "faux_rigor_hits": faux_hits,
        "faux_rigor_per_item": round(faux_per_item, 3),
        "faux_rigor_rate_per_100u": round(faux_rate, 3),
        "faux_rigor_triggers": faux_triggers,
        "layer0_hits": layer0_hits,
        "layer0_per_item": round(layer0_per_item, 3),
        "layer0_triggers": layer0_triggers,
        "foreign_surprisal_bits_per_100c": round(surprisal, 3),
    }


def score_normative_goodness(
    text: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
) -> dict[str, Any]:
    """Flag obvious LLM packaging (shells, faux-rigor, metric walls, oversized bullets).

    Uses per-item counts rather than per-100-unit ratios for penalties so trimming filler words
    to make a bullet more concise never inflates a penalty (fixing the OOS Run 2 denominator-shrink bug).
    """
    feat = extract_normative_features(
        text,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
    )

    # Length-invariant per-item ceilings (trimming fluff never triggers a penalty):
    #   - > 5.0 metrics in a single bullet flags metric-quota stuffing without hurting tight 2-metric bullets
    #   - > 2.0 bold spans in a single bullet flags visual measles
    metric_excess = max(0.0, feat["metrics_per_item"] - 5.0)
    bold_excess = max(0.0, feat["bold_per_item"] - 2.0)
    crowd_excess = max(0.0, (feat["avg_item_units"] - 125.0) / 25.0)

    penalties = {
        "layer0_grammar_calque": round(2.2 * feat["layer0_per_item"], 3),
        "conceptual_shells": round(1.8 * feat["conceptual_shells_per_item"], 3),
        "faux_rigor_packaging": round(1.8 * feat["faux_rigor_per_item"], 3),
        "long_colon_headers": round(0.45 * feat["colon_header_excess_units"], 3),
        "metric_quota_excess": round(0.95 * metric_excess, 3),
        "bold_overload": round(0.95 * bold_excess, 3),
        "mega_item_crowding": round(1.25 * crowd_excess, 3),
        "voice_surprisal": round(0.75 * feat["foreign_surprisal_bits_per_100c"], 3),
    }
    total_penalty = sum(penalties.values())
    restrained_specificity_bonus = (
        0.5 if 1 <= feat["metric_count"] and feat["metrics_per_item"] <= 5.0 else 0.0
    )
    g_score = round(10.0 + restrained_specificity_bonus - total_penalty, 3)

    diagnostics: list[str] = []
    if feat["layer0_triggers"]:
        l0_kinds = ", ".join(f"{k}={v}" for k, v in feat["layer0_triggers"].items())
        diagnostics.append(
            f"Fix Layer-0 grammar / translationese calque defects ({l0_kinds}) under 80% ASD-STE100."
        )
    if feat["conceptual_shells_found"]:
        diagnostics.append(
            f"Replace abstract conceptual shells ({', '.join(feat['conceptual_shells_found'][:5])}) with concrete actions."
        )
    if feat["faux_rigor_triggers"]:
        kinds = ", ".join(f"{k}={v}" for k, v in feat["faux_rigor_triggers"].items())
        diagnostics.append(
            f"Strip faux-rigor / schematic compression markers ({kinds}); state causal mechanisms in plain prose."
        )
    if feat["colon_header_excess_units"] > 1.5:
        diagnostics.append(
            "Shorten long styled colon headers to <=3 words (a concrete system/module name) or open directly with an action verb."
        )
    if bold_excess > 0.2 or metric_excess > 0.4:
        diagnostics.append(
            f"Curb emphasis/metric overload (bold/item={feat['bold_per_item']}, metrics/item={feat['metrics_per_item']}): highlight at most 1-2 decisive outcome shifts."
        )
    if crowd_excess > 0.2:
        diagnostics.append(
            f"Split overcrowded mega-bullet (avg {feat['avg_item_units']} units > 125 limit) into distinct single-idea rows."
        )

    if g_score >= 6.5:
        verdict = "no_obvious_packaging"
    elif g_score >= 1.5:
        verdict = "some_packaging"
    else:
        verdict = "heavy_packaging"

    return {
        "normative_g_score": g_score,
        "verdict": verdict,
        "features": feat,
        "penalties": penalties,
        "diagnostics": diagnostics,
    }


def build_blind_judge_prompts(pairs: list[dict[str, Any]], *, reverse_order: bool = False) -> str:
    """Render a zero-hint, de-branded blind A/B evaluation sheet for an off-the-shelf LLM-as-a-Judge.

    When reverse_order=False: Candidate 1 = human_gold, Candidate 2 = llm_counterfeit (for odd index,
    deterministically alternated by pair index so base order itself is 50/50 balanced!).
    When reverse_order=True: Exact mirror swap of Candidate 1 and Candidate 2 for position-bias auditing.
    """
    lines = [
        "You are a technical hiring manager reviewing pairs of resume excerpts.",
        "Within each pair, Candidate 1 and Candidate 2 describe the EXACT SAME underlying engineering work.",
        "For every pair listed below, pick which version is the stronger, higher-quality engineering resume entry.",
        "Return ONLY valid JSON: a list of objects [{\"id\": \"P01\", \"winner\": 1, \"reason\": \"...\"}, ...] with winner in {1, 2}. No ties.",
        "",
    ]
    for idx, p in enumerate(pairs):
        human_is_1 = (idx % 2 == 0)
        if reverse_order:
            human_is_1 = not human_is_1
        c1 = p["human_gold"] if human_is_1 else p["llm_counterfeit"]
        c2 = p["llm_counterfeit"] if human_is_1 else p["human_gold"]
        lines.append(f"=== {p['id']} ({p['lang'].upper()}) ===")
        lines.append("[Candidate 1]")
        lines.append(c1)
        lines.append("[Candidate 2]")
        lines.append(c2)
        lines.append("")
    return "\n".join(lines)


def map_blind_vote_to_human_win(pair_index: int, winner_num: int, *, reverse_order: bool = False) -> bool:
    """Map an anonymized Candidate 1 / Candidate 2 vote back to whether human_gold won."""
    human_is_1 = (pair_index % 2 == 0)
    if reverse_order:
        human_is_1 = not human_is_1
    if winner_num not in (1, 2):
        raise ValueError(f"winner must be 1 or 2, got {winner_num!r}")
    return (winner_num == 1 and human_is_1) or (winner_num == 2 and not human_is_1)


_CROSS_PAIR_FAMILY: dict[str, str] = {
    "P04": "order_lambda",
    "P13": "order_lambda",
    "P06": "docker_ci",
    "P18": "docker_ci",
    "P08": "oom_probe",
    "P19": "oom_probe",
    "P11": "replica_voice",
    "P16": "replica_voice",
    "P12": "akribeia_sessions",
    "P17": "akribeia_sessions",
}


def build_split_cohort_pointwise_prompts(
    pairs: list[dict[str, Any]],
    *,
    seed: int = 20261213,
) -> dict[str, Any]:
    """Partition all unique texts from 20 matched pairs into 4 disjoint reference-free cohorts (Alpha..Delta).

    Guarantees ZERO twin, shared-base, or cross-lingual translation co-occurrence (up to 4 variants per
    project family -> 4 cohorts by Pigeonhole Principle), while balancing Human Gold vs Counterfeit.
    """
    groups: list[list[dict[str, Any]]] = []
    group_idx_by_family: dict[str, int] = {}
    variant_idx_by_norm_text: dict[tuple[int, str], int] = {}

    for p in pairs:
        fam = _CROSS_PAIR_FAMILY.get(p["id"], p["id"])
        if fam not in group_idx_by_family:
            group_idx_by_family[fam] = len(groups)
            groups.append([])
        g_i = group_idx_by_family[fam]

        for arm_name in ("human_gold", "llm_counterfeit"):
            txt = p[arm_name]
            norm_t = re.sub(r"\s+", " ", txt).strip()
            key = (g_i, norm_t)
            if key not in variant_idx_by_norm_text:
                variant_idx_by_norm_text[key] = len(groups[g_i])
                groups[g_i].append({
                    "arm": arm_name,
                    "lang": p["lang"],
                    "text": txt,
                    "pair_refs": [(p["id"], arm_name)],
                    "group_id": g_i,
                    "family": fam,
                })
            else:
                v_i = variant_idx_by_norm_text[key]
                groups[g_i][v_i]["pair_refs"].append((p["id"], arm_name))

    cohorts_raw: tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]] = (
        [], [], [], [],
    )
    for g_idx, variants in enumerate(groups):
        if len(variants) > 4:
            raise ValueError(f"Project family {g_idx} has {len(variants)} > 4 variants; cannot 4-color without collision.")
        for offset, var in enumerate(variants):
            target_c = (g_idx + offset) % 4
            cohorts_raw[target_c].append(var)

    cohort_names = ("alpha", "beta", "gamma", "delta")
    prefixes = ("A", "B", "G", "D")
    prompts: dict[str, str] = {}
    keys: dict[str, list[dict[str, Any]]] = {}

    for c_idx, (cname, prefix) in enumerate(zip(cohort_names, prefixes)):
        items = list(cohorts_raw[c_idx])
        seen_groups = [it["group_id"] for it in items]
        if len(seen_groups) != len(set(seen_groups)):
            raise AssertionError(f"Cohort {cname} contains duplicate project family!")
        rng = random.Random(seed + c_idx)
        rng.shuffle(items)

        header = [
            f"You are a technical hiring manager screening {len(items)} independent resume excerpts from different applicants.",
            "Evaluate each excerpt purely on its standalone engineering resume quality, credibility, and impact.",
            "Assign an integer score from 1 to 100 (use fine-grained integers like 64, 73, 81, 88 to avoid unnecessary ties).",
            f"Return ONLY valid JSON: a list of {len(items)} objects [{{\"id\": \"{prefix}01\", \"score\": 78, \"reason\": \"short phrase\"}}, ...].",
            "",
        ]
        ckey: list[dict[str, Any]] = []
        for i, it in enumerate(items, start=1):
            cid = f"{prefix}{i:02d}"
            ckey.append({
                "cohort_id": cid,
                "arm": it["arm"],
                "lang": it["lang"],
                "group_id": it["group_id"],
                "family": it["family"],
                "pair_refs": it["pair_refs"],
            })
            header.append(f"=== {cid} ({it['lang'].upper()}) ===")
            header.append(it["text"])
            header.append("")
        prompts[f"{cname}_prompt"] = "\n".join(header)
        keys[f"{cname}_key"] = ckey

    return {
        "seed": seed,
        **prompts,
        **keys,
    }


def evaluate_matched_pairs(
    pairs_path: Path,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
    judge_runs: list[dict[str, Any]] | None = None,
    pointwise_runs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare Replica v0.4 (1D Anti-Slop), Replica v0.5 (2D Normative), and optional Position-Swapped LLM Judges."""
    raw = json.loads(pairs_path.read_text(encoding="utf-8"))
    pairs: list[dict[str, Any]] = raw["pairs"] if isinstance(raw, dict) else raw

    v04_rows: list[dict[str, Any]] = []
    v05_rows: list[dict[str, Any]] = []

    for p in pairs:
        h_txt = p["human_gold"]
        c_txt = p["llm_counterfeit"]

        # Arm 2: Replica v0.4.3 1D Taste & Signal Index (information.py)
        h_v04 = score_information_taste(
            re.sub(r"[*`]", "", h_txt),
            personal_term_counts=personal_term_counts,
            personal_corpus_chars=personal_corpus_chars,
        )["taste_signal_index"]
        c_v04 = score_information_taste(
            re.sub(r"[*`]", "", c_txt),
            personal_term_counts=personal_term_counts,
            personal_corpus_chars=personal_corpus_chars,
        )["taste_signal_index"]
        v04_rows.append({
            "id": p["id"],
            "regime": p["regime"],
            "lang": p["lang"],
            "human_score": h_v04,
            "counterfeit_score": c_v04,
            "human_win": h_v04 > c_v04,
            "tie": h_v04 == c_v04,
        })

        # Arm 3: Replica v0.5 2D Doubly-Contrastive Normative Score
        h_v05 = score_normative_goodness(
            h_txt,
            personal_term_counts=personal_term_counts,
            personal_corpus_chars=personal_corpus_chars,
        )["normative_g_score"]
        c_v05 = score_normative_goodness(
            c_txt,
            personal_term_counts=personal_term_counts,
            personal_corpus_chars=personal_corpus_chars,
        )["normative_g_score"]
        v05_rows.append({
            "id": p["id"],
            "regime": p["regime"],
            "lang": p["lang"],
            "human_score": h_v05,
            "counterfeit_score": c_v05,
            "human_win": h_v05 > c_v05,
            "tie": h_v05 == c_v05,
        })

    def _summarize_det(rows: list[dict[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for label, sub in [
            ("overall", rows),
            ("standard_llm_polish", [r for r in rows if r["regime"] == "standard_llm_polish"]),
            ("hard_faux_rigor", [r for r in rows if r["regime"] == "hard_faux_rigor"]),
        ]:
            wins = sum(1 for r in sub if r["human_win"])
            ties = sum(1 for r in sub if r["tie"])
            losses = len(sub) - wins - ties
            out[label] = {
                "n": len(sub),
                "human_wins": wins,
                "counterfeit_wins": losses,
                "ties": ties,
                "human_win_rate": round((wins + 0.5 * ties) / max(1, len(sub)), 4),
                "sign_test_p": exact_two_sided_sign_p(wins, losses),
            }
        return out

    judge_summaries: list[dict[str, Any]] = []
    if judge_runs:
        idx_by_id = {p["id"]: i for i, p in enumerate(pairs)}
        reg_by_id = {p["id"]: p["regime"] for p in pairs}
        for jrun in judge_runs:
            fwd_map = {v["id"]: int(v["winner"]) for v in jrun["forward_votes"]}
            rev_map = {v["id"]: int(v["winner"]) for v in jrun["reverse_votes"]}
            pair_outcomes: list[dict[str, Any]] = []
            for p in pairs:
                pid = p["id"]
                idx = idx_by_id[pid]
                h_fwd = map_blind_vote_to_human_win(idx, fwd_map[pid], reverse_order=False)
                h_rev = map_blind_vote_to_human_win(idx, rev_map[pid], reverse_order=True)
                pair_outcomes.append({
                    "id": pid,
                    "regime": reg_by_id[pid],
                    "human_win_forward": h_fwd,
                    "human_win_reverse": h_rev,
                    "consistent_human_win": h_fwd and h_rev,
                    "consistent_counterfeit_win": (not h_fwd) and (not h_rev),
                    "position_flip": h_fwd != h_rev,
                })
            buckets: dict[str, Any] = {}
            for label, sub in [
                ("overall", pair_outcomes),
                ("standard_llm_polish", [r for r in pair_outcomes if r["regime"] == "standard_llm_polish"]),
                ("hard_faux_rigor", [r for r in pair_outcomes if r["regime"] == "hard_faux_rigor"]),
            ]:
                c_h = sum(1 for r in sub if r["consistent_human_win"])
                c_l = sum(1 for r in sub if r["consistent_counterfeit_win"])
                flips = sum(1 for r in sub if r["position_flip"])
                debiased_rate = round((c_h + 0.5 * flips) / max(1, len(sub)), 4)
                buckets[label] = {
                    "n": len(sub),
                    "consistent_human_wins": c_h,
                    "consistent_counterfeit_wins": c_l,
                    "position_flips": flips,
                    "debiased_human_win_rate": debiased_rate,
                    "sign_test_p": exact_two_sided_sign_p(c_h, c_l),
                }
            judge_summaries.append({
                "judge_name": jrun["judge_name"],
                "summary": buckets,
                "details": pair_outcomes,
            })

    pointwise_summaries: list[dict[str, Any]] = []
    if pointwise_runs:
        for prun in pointwise_runs:
            seed = int(prun.get("seed", 20261213))
            split = build_split_cohort_pointwise_prompts(pairs, seed=seed)
            by_pair: dict[str, dict[str, Any]] = {p["id"]: {"id": p["id"], "regime": p["regime"]} for p in pairs}
            cohort_means: dict[str, float] = {}
            for cname in ("alpha", "beta", "gamma", "delta"):
                c_list = prun[f"{cname}_scores"]
                c_scores = {s["id"]: float(s["score"]) for s in c_list}
                c_reasons = {s["id"]: str(s.get("reason", "")) for s in c_list}
                c_mean = statistics.mean(c_scores.values())
                cohort_means[cname] = round(c_mean, 2)
                for entry in split[f"{cname}_key"]:
                    cid = entry["cohort_id"]
                    payload = {
                        "raw": c_scores[cid],
                        "centered": round(c_scores[cid] - c_mean, 4),
                        "cohort_id": cid,
                        "reason": c_reasons[cid],
                    }
                    for pid, arm_name in entry["pair_refs"]:
                        by_pair[pid][arm_name] = payload

            pw_rows: list[dict[str, Any]] = []
            for p in pairs:
                row = by_pair[p["id"]]
                h = row["human_gold"]
                c = row["llm_counterfeit"]
                pw_rows.append({
                    "id": p["id"],
                    "regime": p["regime"],
                    "lang": p["lang"],
                    "human_raw": h["raw"],
                    "counterfeit_raw": c["raw"],
                    # Decide on raw scores: same judge, same rubric, same 1-100 scale. Cohort-mean centering
                    # is reported for reference only, because cohorts are not perfectly arm-balanced and
                    # centering would penalize whichever arm dominates a cohort.
                    "human_score": h["raw"],
                    "counterfeit_score": c["raw"],
                    "human_centered": h["centered"],
                    "counterfeit_centered": c["centered"],
                    "human_win": h["raw"] > c["raw"],
                    "tie": h["raw"] == c["raw"],
                    "human_reason": h["reason"],
                    "counterfeit_reason": c["reason"],
                })
            pointwise_summaries.append({
                "judge_name": prun["judge_name"],
                "cohort_means": cohort_means,
                "mean_human_raw": round(statistics.mean(r["human_raw"] for r in pw_rows), 2),
                "mean_counterfeit_raw": round(statistics.mean(r["counterfeit_raw"] for r in pw_rows), 2),
                "summary": _summarize_det(pw_rows),
                "details": pw_rows,
            })

    return {
        "n_pairs": len(pairs),
        "replica_v04_1d": {
            "summary": _summarize_det(v04_rows),
            "details": v04_rows,
        },
        "replica_v05_normative": {
            "summary": _summarize_det(v05_rows),
            "details": v05_rows,
        },
        "llm_judges": judge_summaries,
        "pointwise_llm_judges": pointwise_summaries,
    }


def format_normative_benchmark_markdown(report: dict[str, Any]) -> str:
    """Format the 3-arm matched-fact benchmark results as an inspectable Markdown table."""
    lines = [
        f"# Replica v0.5 Matched-Fact Normative Benchmark (`N = {report['n_pairs']}` De-Branded Pairs)",
        "",
        "| Evaluator Arm | Overall Human-Gold Win Rate (`N=20`) | Regime 1: Standard LLM Polish (`N=10`) | Regime 2: Hard Faux-Rigor & Metric Wall (`N=10`) | Overall Sign-Test `p` |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for j in report.get("llm_judges", []):
        s = j["summary"]
        o, r1, r2 = s["overall"], s["standard_llm_polish"], s["hard_faux_rigor"]
        lines.append(
            f"| **Pairwise LLM Judge (`{j['judge_name']}`, position-swapped)** | "
            f"`{o['debiased_human_win_rate']*100:.1f}%` ({o['consistent_human_wins']}W / {o['consistent_counterfeit_wins']}L / {o['position_flips']}Flip) | "
            f"`{r1['debiased_human_win_rate']*100:.1f}%` ({r1['consistent_human_wins']}W/{r1['consistent_counterfeit_wins']}L/{r1['position_flips']}F) | "
            f"`{r2['debiased_human_win_rate']*100:.1f}%` ({r2['consistent_human_wins']}W/{r2['consistent_counterfeit_wins']}L/{r2['position_flips']}F) | "
            f"`{o['sign_test_p']:.6f}` |"
        )
    for pj in report.get("pointwise_llm_judges", []):
        s = pj["summary"]
        o, r1, r2 = s["overall"], s["standard_llm_polish"], s["hard_faux_rigor"]
        lines.append(
            f"| **Pointwise Ref-Free LLM Judge (`{pj['judge_name']}`, split-cohort)** | "
            f"`{o['human_win_rate']*100:.1f}%` ({o['human_wins']}W / {o['counterfeit_wins']}L / {o['ties']}T) | "
            f"`{r1['human_win_rate']*100:.1f}%` ({r1['human_wins']}W/{r1['counterfeit_wins']}L) | "
            f"`{r2['human_win_rate']*100:.1f}%` ({r2['human_wins']}W/{r2['counterfeit_wins']}L) | "
            f"`{o['sign_test_p']:.6f}` |"
        )
    for key, title in [
        ("replica_v04_1d", "Replica v0.4.3 (1D Anti-Slop + Monotonic SFR)"),
        ("replica_v05_normative", "Replica v0.5 (2D Doubly-Contrastive Normative)"),
    ]:
        s = report[key]["summary"]
        o, r1, r2 = s["overall"], s["standard_llm_polish"], s["hard_faux_rigor"]
        lines.append(
            f"| **{title}** | "
            f"`{o['human_win_rate']*100:.1f}%` ({o['human_wins']}W / {o['counterfeit_wins']}L / {o['ties']}T) | "
            f"`{r1['human_win_rate']*100:.1f}%` ({r1['human_wins']}W/{r1['counterfeit_wins']}L) | "
            f"`{r2['human_win_rate']*100:.1f}%` ({r2['human_wins']}W/{r2['counterfeit_wins']}L) | "
            f"`{o['sign_test_p']:.6f}` |"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Reference-Anchored Revision Auditor (compare_revision)
# ---------------------------------------------------------------------------
# Empirically motivated by Phase 2 + OOS Runs 1 & 2: single-text scoring cannot
# detect dropped specifics, eroded epistemic boundaries, or newly injected
# overclaims without comparing a candidate revision against its source draft.

_EPISTEMIC_GROUPS_ZH: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("proposal_framing", ("假说", "提案", "草案", "原型")),
    ("measured_absence", ("未再出现", "未再上升", "尚未复现", "未复现")),
    ("scoped_compat", ("保持兼容", "基本兼容", "部分兼容")),
    ("approx_bound", ("大约", "约 ", "约6", "约9", "左右", "初步", "仅在")),
)
_DOC_AS_RUNTIME_MISMATCH_RE = re.compile(
    r"(?:提案|假说|草案|提议)(?=(?:已|已经|在生产环境|在线上)?(?:试运行|上线运行|稳定运行|平稳运行|投入运行|并网运行))"
)

_EPISTEMIC_GROUPS_EN: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("proposal_framing", ("proposal", "proposals", "proposing", "proposed", "hypothesis", "prototype", "draft")),
    ("approx_bound", ("~", "approx", "approximately", "roughly", "preliminary", "pilot")),
)

_INFLATION_ZH: tuple[str, ...] = (
    "零漏报", "完全兼容", "核心开发者", "核心贡献者", "核心研发", "成功", "高效",
    "杜绝", "显著", "大幅", "极致", "无缝", "痛点", "提升稳定性", "打造", "达成",
    "从 0 到 1", "从0到1", "全面",
)

_INFLATION_EN: tuple[str, ...] = (
    "strict", "rigorous", "mission-critical", "high-throughput", "low-latency",
    "cutting-edge", "seamless", "seamlessly", "transformative", "revolutionized",
    "spearheaded", "end-to-end", "holistic", "synergy", "synergies", "paradigm",
    "ecosystem", "successfully", "dramatically", "significantly", "flawless",
    "best-in-class", "world-class", "zero-downtime", "100%",
)

_TECH_ALIAS_CANON: dict[str, str] = {
    "k8s": "kubernetes",
    "kubernetes": "kubernetes",
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "dlq": "dlq",
    "dead-letter": "dlq",
    "sso": "sso",
    "ci/cd": "ci",
    "ci": "ci",
    "持续集成": "ci",
}

_NUM_EXTRACT_RE = re.compile(r"(?<![A-Za-z0-9_])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)")
_TECH_TOKEN_RE = re.compile(
    r"\b(?:[A-Z]{2,}[A-Za-z0-9/+.-]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[a-z]+[A-Z][A-Za-z0-9]*|cgroup|jQuery|gRPC|esbuild|vLLM|p99|p95|p50)\b"
)
_MID_SENT_PROPER_RE = re.compile(
    r"(?:(?<=[a-z0-9\u4e00-\u9fff,;:(/]\s)|(?<=[\u4e00-\u9fff]))([A-Z][a-z][A-Za-z0-9+#.-]{0,20})\b"
)
_TECH_STOP_EN = frozenset({
    "IT", "US", "UK", "OK", "OR", "IN", "ON", "AT", "TO", "BY", "OF", "AS", "IS", "AN", "AI",
})
_COMMON_PROPER_STOP_EN = frozenset({
    "the", "this", "that", "these", "those", "with", "from", "into", "across", "under", "using",
    "via", "before", "after", "while", "where", "when", "within", "over", "between", "through",
    "built", "designed", "replaced", "migrated", "evaluated", "added", "reduced", "saved",
    "introduced", "worked", "developed", "rewrote", "drafted", "hardened", "investigated",
    "audited", "engineered", "implemented", "architected", "deployed", "maintained", "authored",
    "conducted", "established", "resolved", "eliminated", "modernized", "optimized", "diagnosed",
    "candidate", "version", "system", "systems", "platform", "service", "services", "project",
    "team", "company", "china", "english", "chinese", "reserved", "instances", "savings", "plans",
    "hub", "spoke", "time", "profiler", "interaction", "proposals", "autocorrelation", "control",
    "three-layer", "voice", "modeling", "post-write", "hook", "wiring", "spec", "completion",
    "recommendations", "function", "calling", "open", "unified", "core", "bulk",
})


def _extract_numeric_anchors(text: str) -> set[str]:
    out: set[str] = set()
    for m in _NUM_EXTRACT_RE.finditer(text):
        val = m.group(1).replace(",", "")
        if val.endswith(".0"):
            val = val[:-2]
        out.add(val)
    return out


def _extract_tech_anchors(text: str) -> set[str]:
    raw_tokens = list(_TECH_TOKEN_RE.findall(text))
    for m in _MID_SENT_PROPER_RE.finditer(text):
        cand = m.group(1).strip(".,;:()[]{}")
        if cand and cand.lower() not in _COMMON_PROPER_STOP_EN:
            raw_tokens.append(cand)
    out: set[str] = set()
    for tok in raw_tokens:
        clean = tok.strip(".,;:()[]{}")
        if not clean or clean in _TECH_STOP_EN or clean.lower() in _COMMON_PROPER_STOP_EN:
            continue
        low = clean.lower()
        out.add(_TECH_ALIAS_CANON.get(low, low))
    low_all = text.lower()
    for alias, canon in _TECH_ALIAS_CANON.items():
        if alias in low_all and canon not in out:
            if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", low_all):
                out.add(canon)
    return out


def _has_term(text: str, term: str, *, is_en: bool) -> bool:
    if is_en:
        if term in ("~", "100%"):
            return term in text
        return bool(re.search(rf"\b{re.escape(term)}\b", text.lower()))
    if term == "约 ":
        return bool(re.search(r"约\s*\d", text))
    return term in text


def _has_weak_ownership_blurb(text: str) -> bool:
    """Detect product-blurb entries lacking a personal action verb (e.g. 'Module: Open source library...')."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        return False
    blurb_hits = 0
    for ln in lines:
        if re.match(r"^[A-Za-z][A-Za-z0-9_-]{1,24}:\s+(?:Open[- ]source|Unified|Bulk|Core)\b", ln):
            if not re.search(r"\b(?:Built|Developed|Engineered|Designed|Implemented|Led|Architected|Maintained|Created)\b", ln):
                blurb_hits += 1
    return blurb_hits >= 1


def compare_revision(
    source: str,
    candidate: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
    compiled_principles: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Reference-anchored audit of a candidate revision against its source text.

    Flags objective revision regressions that single-text scoring misses:
      1. bullet_collapse: merging >=2 distinct source bullets into fewer lines
      2. dropped_anchors: losing concrete numbers or named technical identifiers
      3. epistemic_erosion: deleting uncertainty/proposal qualifiers ('假说', 'proposal', '~', '未再出现')
      4. added_inflation: injecting ungrounded absolutes, puffery, corporate shells, or faux-rigor absent in source
    """
    src_lines = [ln.strip() for ln in source.strip().splitlines() if ln.strip()]
    cand_lines = [ln.strip() for ln in candidate.strip().splitlines() if ln.strip()]

    # 1. Bullet collapse
    bullet_collapse = len(src_lines) >= 2 and len(cand_lines) < len(src_lines)
    collapsed_lines = max(0, len(src_lines) - len(cand_lines)) if bullet_collapse else 0

    # 2. Dropped numeric & named technical anchors
    src_nums = _extract_numeric_anchors(source)
    cand_nums = _extract_numeric_anchors(candidate)
    dropped_numbers = sorted(src_nums - cand_nums)

    src_tech = _extract_tech_anchors(source)
    cand_tech = _extract_tech_anchors(candidate)
    dropped_tech = sorted(src_tech - cand_tech)

    # 3. Epistemic boundary erosion (source qualified a claim; candidate silently dropped all markers in that group)
    # Exclude broken document-as-runtime nouns ('提案已试运行') so fixing Layer-0 subject-verb errors is not penalized.
    src_epistemic_zh = _DOC_AS_RUNTIME_MISMATCH_RE.sub("", source)
    epistemic_erosions: list[str] = []
    for grp_name, markers in _EPISTEMIC_GROUPS_ZH:
        check_src = src_epistemic_zh if grp_name == "proposal_framing" else source
        src_hits = [m for m in markers if _has_term(check_src, m, is_en=False)]
        if src_hits and not any(_has_term(candidate, m, is_en=False) for m in markers):
            epistemic_erosions.append(f"{grp_name}:dropped({','.join(src_hits)})")
    for grp_name, markers in _EPISTEMIC_GROUPS_EN:
        src_hits = [m for m in markers if _has_term(source, m, is_en=True)]
        if src_hits and not any(_has_term(candidate, m, is_en=True) for m in markers):
            epistemic_erosions.append(f"{grp_name}:dropped({','.join(src_hits)})")

    # 4. Added inflation, conceptual shells, & faux-rigor markers (delta-only: absent in source, present in candidate)
    added_inflation: list[str] = []
    for w in _INFLATION_ZH:
        if _has_term(candidate, w, is_en=False) and not _has_term(source, w, is_en=False):
            added_inflation.append(w)
    for w in _INFLATION_EN:
        if _has_term(candidate, w, is_en=True) and not _has_term(source, w, is_en=True):
            added_inflation.append(w)

    src_score = score_normative_goodness(
        source,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
    )
    cand_score = score_normative_goodness(
        candidate,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
    )
    added_shells = sorted(
        set(cand_score["features"]["conceptual_shells_found"])
        - set(src_score["features"]["conceptual_shells_found"])
    )
    removed_shells = sorted(
        set(src_score["features"]["conceptual_shells_found"])
        - set(cand_score["features"]["conceptual_shells_found"])
    )
    added_faux = sorted(
        set(cand_score["features"]["faux_rigor_triggers"].keys())
        - set(src_score["features"]["faux_rigor_triggers"].keys())
    )
    src_l0_quotes = {f"{h['rule_id']}:{h['quote']}" for h in detect_layer0_issues(source)}
    cand_l0_quotes = {f"{h['rule_id']}:{h['quote']}" for h in detect_layer0_issues(candidate)}
    added_layer0 = sorted(cand_l0_quotes - src_l0_quotes)
    removed_layer0 = sorted(src_l0_quotes - cand_l0_quotes)
    added_styled_header = (
        cand_score["features"]["colon_header_excess_units"]
        > src_score["features"]["colon_header_excess_units"] + 1.5
    )

    # Deduplicate overlap between added_inflation and added_shells
    added_inflation_only = [w for w in added_inflation if w not in added_shells]

    # Regression penalty (0.0 means clean revision with zero objective regressions)
    regression_components = {
        "added_layer0_defects": round(2.6 * len(added_layer0), 3),
        "bullet_collapse": round(2.5 * collapsed_lines, 3),
        "dropped_numbers": round(1.8 * len(dropped_numbers), 3),
        "dropped_tech_tokens": round(1.2 * len(dropped_tech), 3),
        "epistemic_erosion": round(2.2 * len(epistemic_erosions), 3),
        "added_inflation": round(1.0 * len(added_inflation_only), 3),
        "added_shells": round(1.8 * len(added_shells), 3),
        "added_faux_rigor": round(2.0 * len(added_faux) + (2.0 if added_styled_header else 0.0), 3),
    }
    regression_score = round(sum(regression_components.values()), 3)

    # Positive gain signals (only counted when regression_score is near zero)
    ownership_gain = _has_weak_ownership_blurb(source) and not _has_weak_ownership_blurb(candidate)
    layer0_cleaned = len(removed_layer0) > 0 and len(added_layer0) == 0
    packaging_cleaned = len(removed_shells) > 0 or layer0_cleaned or (
        cand_score["normative_g_score"] > src_score["normative_g_score"] + 1.0
    )

    reasons: list[str] = []
    if added_layer0:
        reasons.append(f"Introduced Layer-0 grammar or translationese calque defect(s): {', '.join(added_layer0[:4])}.")
    if bullet_collapse:
        reasons.append(f"Collapsed {len(src_lines)} bullets into {len(cand_lines)} run-on block(s).")
    if dropped_numbers:
        reasons.append(f"Dropped numeric anchors from source: {', '.join(dropped_numbers[:6])}.")
    if dropped_tech:
        reasons.append(f"Dropped named technical anchors from source: {', '.join(dropped_tech[:6])}.")
    if epistemic_erosions:
        reasons.append(f"Eroded epistemic qualifiers from source: {', '.join(epistemic_erosions)}.")
    if added_shells:
        reasons.append(f"Introduced corporate/conceptual shells absent in source: {', '.join(added_shells)}.")
    if added_inflation_only:
        reasons.append(f"Injected ungrounded overclaims/puffery absent in source: {', '.join(added_inflation_only[:6])}.")
    if added_faux or added_styled_header:
        markers = list(added_faux) + (["styled_long_colon_header"] if added_styled_header else [])
        reasons.append(f"Introduced faux-rigor packaging absent in source: {', '.join(markers)}.")

    principle_preference = "none"
    fired_principles: list[dict[str, Any]] = []
    if regression_score >= 1.5:
        verdict = "keep_source"
    elif regression_score == 0.0 and (ownership_gain or packaging_cleaned):
        verdict = "accept_revision"
        if ownership_gain:
            reasons.append("Clarified personal engineering ownership on product-blurb opener with zero regressions.")
        if layer0_cleaned:
            reasons.append(f"Eliminated Layer-0 grammar/calque defect(s) ({', '.join(removed_layer0[:4])}) with zero regressions.")
        if packaging_cleaned and not layer0_cleaned:
            reasons.append("Removed packaging/shells from source with zero regressions.")
    else:
        verdict = "tie_or_stylistic"
        if compiled_principles and compiled_principles.get("principles"):
            from .induce import score_pair_with_principles

            p_res = score_pair_with_principles(compiled_principles, source, candidate)
            fired_principles = p_res["fired_principles"]
            if p_res["winner"] == 1:
                principle_preference = "prefer_source"
                verdict = "prefer_source_by_principles"
                reasons.append(
                    f"Personal induced principles prefer source (margin={p_res['margin']}: {', '.join(x['id'] for x in fired_principles)})."
                )
            elif p_res["winner"] == 2:
                principle_preference = "prefer_candidate"
                verdict = "prefer_revision_by_principles"
                reasons.append(
                    f"Personal induced principles prefer candidate (margin={abs(p_res['margin'])}: {', '.join(x['id'] for x in fired_principles)})."
                )
            else:
                principle_preference = "tie"

    return {
        "verdict": verdict,
        "regression_score": regression_score,
        "regression_components": regression_components,
        "bullet_collapse": bullet_collapse,
        "source_lines": len(src_lines),
        "candidate_lines": len(cand_lines),
        "dropped_numbers": dropped_numbers,
        "dropped_tech_tokens": dropped_tech,
        "epistemic_erosions": epistemic_erosions,
        "added_shells": added_shells,
        "added_inflation": added_inflation_only,
        "added_faux_rigor": added_faux,
        "added_layer0_defects": added_layer0,
        "removed_layer0_defects": removed_layer0,
        "ownership_gain": ownership_gain,
        "principle_preference": principle_preference,
        "fired_principles": fired_principles,
        "source_g_score": src_score["normative_g_score"],
        "candidate_g_score": cand_score["normative_g_score"],
        "reasons": reasons,
    }


def format_revision_audit_markdown(audit: dict[str, Any]) -> str:
    """Format a reference-anchored revision audit as concise Markdown."""
    lines = [
        "# Replica v0.5 Reference-Anchored Revision Audit",
        f"- **Verdict**: `{audit['verdict']}` (`regression_score = {audit['regression_score']}`)",
        f"- **Lines**: `{audit['source_lines']} -> {audit['candidate_lines']}` | **Single-Text Packaging Score**: `{audit['source_g_score']} -> {audit['candidate_g_score']}`",
    ]
    if audit["reasons"]:
        lines.append("- **Findings**:")
        for r in audit["reasons"]:
            lines.append(f"  - {r}")
    else:
        lines.append("- **Findings**: No objective regressions detected (stylistic micro-edit; defer to personal taste).")
    return "\n".join(lines)

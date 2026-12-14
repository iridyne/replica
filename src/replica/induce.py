"""Replica v0.5 Phase 3 — Active Boundary Principle Induction & Sealed Holdout Gate (stdlib-only).

Induces a compact, inspectable, executable set of normative quality principles from sparse human
pairwise A/B judgments (e.g. 10 high-information boundary pairs), prunes redundant or overfit
rules via true out-of-fold Leave-One-Out Cross-Validation (LOOCV) inside the training set, and
evaluates the frozen rule set once on a sealed holdout set (accuracy >= 80%, Cohen's kappa >= 0.60).

Genre-agnostic by construction: works identically on resumes, GitHub READMEs, and outreach emails
without modifying core induction code, and integrates into .replica/normative_principles.json.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Callable

from .linter import detect_layer0_issues
from .normative import (
    CONCEPTUAL_SHELLS_EN,
    CONCEPTUAL_SHELLS_ZH,
    _EPISTEMIC_GROUPS_EN,
    _EPISTEMIC_GROUPS_ZH,
    _INFLATION_EN,
    _INFLATION_ZH,
    _extract_numeric_anchors,
    _extract_tech_anchors,
    _has_term,
    _has_weak_ownership_blurb,
    cjk_equiv_units,
    exact_two_sided_sign_p,
    extract_normative_features,
)


def _count_list_terms(text: str, zh_terms: tuple[str, ...], en_terms: tuple[str, ...]) -> int:
    hits = sum(text.count(w) for w in zh_terms)
    low = text.lower()
    for w in en_terms:
        if w in ("~", "100%"):
            hits += text.count(w)
        else:
            hits += len(re.findall(rf"\b{re.escape(w)}\b", low))
    return hits


def _epistemic_marker_count(text: str) -> int:
    count = 0
    for _, markers in _EPISTEMIC_GROUPS_ZH:
        if any(_has_term(text, m, is_en=False) for m in markers):
            count += 1
    for _, markers in _EPISTEMIC_GROUPS_EN:
        if any(_has_term(text, m, is_en=True) for m in markers):
            count += 1
    return count


def _line_count(text: str) -> int:
    return len([ln.strip() for ln in text.strip().splitlines() if ln.strip()])


def _has_plain_topic_colon(text: str) -> bool:
    for ln in text.strip().splitlines():
        s = ln.strip()
        if not s or s.startswith("*"):
            continue
        if re.match(r"^[^：:\n]{3,32}[：:]\s*\S", s):
            return True
    return False


def _has_meta_essay_opener(text: str) -> bool:
    """General throat-clearing / meta-essay openers (zero dev-set lexical hardcoding)."""
    s = text.strip()
    cues = (
        "人很难", "众所周知", "在当今", "其实我们", "说白了", "简单来说", "不可否认",
        "In today's", "It is well known", "Basically,", "At the end of the day",
    )
    return any(c in s for c in cues)


_EXPLICIT_BOUNDARY_RE = re.compile(
    r"(?:不能|不判断|不负责|不适用|局限|边界|非目标|尚不|无法|"
    r"\bcannot\b|\bdoes\s+not\b|\bnon-goals?\b|\blimitations?\b|\btrade-?offs?\b|\bout\s+of\s+scope\b)",
    re.IGNORECASE,
)
_ARTIFACT_REF_RE = re.compile(r"(?:https?://\S+|#\d{2,6}\b|\bPR\s*#?\d+\b)", re.IGNORECASE)
_QUESTION_MARK_RE = re.compile(r"[?？]")


def _sign(val: float, eps: float = 1e-6) -> int:
    if val > eps:
        return 1
    if val < -eps:
        return -1
    return 0


def _make_principle_specs() -> list[dict[str, Any]]:
    """Return executable, genre-transferable candidate principles."""

    def v_no_corp_shells(a: str, b: str) -> int:
        sa = _count_list_terms(a, CONCEPTUAL_SHELLS_ZH, CONCEPTUAL_SHELLS_EN)
        sb = _count_list_terms(b, CONCEPTUAL_SHELLS_ZH, CONCEPTUAL_SHELLS_EN)
        return _sign(sb - sa)

    def v_no_faux_rigor(a: str, b: str) -> int:
        fa = extract_normative_features(a)["faux_rigor_hits"]
        fb = extract_normative_features(b)["faux_rigor_hits"]
        return _sign(fb - fa)

    def v_no_styled_headers(a: str, b: str) -> int:
        ha = extract_normative_features(a)["colon_header_excess_units"]
        hb = extract_normative_features(b)["colon_header_excess_units"]
        return _sign(hb - ha, eps=1.0)

    def v_no_inflation(a: str, b: str) -> int:
        ia = _count_list_terms(a, _INFLATION_ZH, _INFLATION_EN)
        ib = _count_list_terms(b, _INFLATION_ZH, _INFLATION_EN)
        return _sign(ib - ia)

    def v_keep_bullet_split(a: str, b: str) -> int:
        a_lines = [ln.strip() for ln in a.strip().splitlines() if ln.strip()]
        b_lines = [ln.strip() for ln in b.strip().splitlines() if ln.strip()]
        la, lb = len(a_lines), len(b_lines)
        if la == lb or not a_lines or not b_lines:
            return 0
        # Only trigger when the fewer-line version actually collapses items into a dense run-on block (>= 95 units)
        if la > lb:
            max_merged = max(cjk_equiv_units(ln) for ln in b_lines)
            return 1 if max_merged >= 95.0 else 0
        max_merged = max(cjk_equiv_units(ln) for ln in a_lines)
        return -1 if max_merged >= 95.0 else 0

    def v_preserve_numeric_anchors(a: str, b: str) -> int:
        na, nb = len(_extract_numeric_anchors(a)), len(_extract_numeric_anchors(b))
        return _sign(na - nb)

    def v_preserve_tech_anchors(a: str, b: str) -> int:
        ta, tb = len(_extract_tech_anchors(a)), len(_extract_tech_anchors(b))
        return _sign(ta - tb)

    def v_preserve_epistemic_scope(a: str, b: str) -> int:
        ea, eb = _epistemic_marker_count(a), _epistemic_marker_count(b)
        return _sign(ea - eb)

    def v_prefer_restrained_bolding(a: str, b: str) -> int:
        ba = extract_normative_features(a)["bold_per_item"]
        bb = extract_normative_features(b)["bold_per_item"]
        return _sign(bb - ba, eps=0.5)

    def v_prefer_concise(a: str, b: str) -> int:
        ua, ub = cjk_equiv_units(a), cjk_equiv_units(b)
        if max(ua, ub) == 0:
            return 0
        if abs(ua - ub) / max(ua, ub) < 0.10:
            return 0
        return 1 if ua < ub else -1

    def v_active_ownership(a: str, b: str) -> int:
        wa, wb = _has_weak_ownership_blurb(a), _has_weak_ownership_blurb(b)
        if wa == wb:
            return 0
        return -1 if wa else 1

    def v_plain_topic_colon(a: str, b: str) -> int:
        ca, cb = _has_plain_topic_colon(a), _has_plain_topic_colon(b)
        if ca == cb:
            return 0
        return 1 if ca else -1

    def v_no_meta_essay_opener(a: str, b: str) -> int:
        ea, eb = _has_meta_essay_opener(a), _has_meta_essay_opener(b)
        if ea == eb:
            return 0
        return -1 if ea else 1

    def v_explicit_boundary(a: str, b: str) -> int:
        ba = 1 if _EXPLICIT_BOUNDARY_RE.search(a) else 0
        bb = 1 if _EXPLICIT_BOUNDARY_RE.search(b) else 0
        return _sign(ba - bb)

    def v_verifiable_artifact_ref(a: str, b: str) -> int:
        ra = len(_ARTIFACT_REF_RE.findall(a))
        rb = len(_ARTIFACT_REF_RE.findall(b))
        return _sign(ra - rb)

    def v_direct_question_ask(a: str, b: str) -> int:
        qa = 1 if _QUESTION_MARK_RE.search(a) else 0
        qb = 1 if _QUESTION_MARK_RE.search(b) else 0
        return _sign(qa - qb)

    def v_layer0_grammar_clarity(a: str, b: str) -> int:
        la = sum(1 for h in detect_layer0_issues(a) if h["rule_id"] != "zh-self-deprecating-disclaimer")
        lb = sum(1 for h in detect_layer0_issues(b) if h["rule_id"] != "zh-self-deprecating-disclaimer")
        return _sign(lb - la)

    def v_no_readme_self_sabotage(a: str, b: str) -> int:
        sa = sum(1 for h in detect_layer0_issues(a) if h["rule_id"] == "zh-self-deprecating-disclaimer")
        sb = sum(1 for h in detect_layer0_issues(b) if h["rule_id"] == "zh-self-deprecating-disclaimer")
        return _sign(sb - sa)

    return [
        {
            "id": "P_LAYER0_GRAMMAR_CLARITY",
            "statement_pos": "Reject broken grammar, dangling prepositional clauses ('针对…易错，'), subject-verb mismatches ('提案试运行'), and machine-translated calques ('差异评论', 'API 契约', '确认卡点').",
            "statement_neg": "",
            "vote": v_layer0_grammar_clarity,
            "bidirectional": False,
        },
        {
            "id": "P_NO_README_SELF_SABOTAGE",
            "statement_pos": "Reject self-deprecating '明确边界：判断不了…' disclaimers in README openings; state concrete capabilities directly.",
            "statement_neg": "",
            "vote": v_no_readme_self_sabotage,
            "bidirectional": False,
        },
        {
            "id": "P_NO_CORP_SHELLS",
            "statement_pos": "Reject corporate/abstract shells ('沉淀', '收口', '赋能', 'synergy', 'paradigm') even when phrasing sounds smoother.",
            "statement_neg": "Prefer formal corporate/abstract platform terminology over plainer verbs.",
            "vote": v_no_corp_shells,
            "bidirectional": False,
        },
        {
            "id": "P_NO_FAUX_RIGOR",
            "statement_pos": "Reject schematic arrow chains, hash flexing, and test-count badges in prose.",
            "statement_neg": "Prefer compact schematic pipeline notation (`A -> B -> C`) and concrete test metrics over wordy disclaimers.",
            "vote": v_no_faux_rigor,
            "bidirectional": True,
        },
        {
            "id": "P_NO_STYLED_HEADERS",
            "statement_pos": "Reject emphasized multi-noun headline shells (*Concept & Paradigm Header:*) before bullets.",
            "statement_neg": "Prefer emphasized multi-noun topic headers before bullets.",
            "vote": v_no_styled_headers,
            "bidirectional": False,
        },
        {
            "id": "P_NO_INFLATION",
            "statement_pos": "Reject ungrounded absolutes and puffery ('零漏报', '完全兼容', '成功', '高效', 'strict', 'rigorous', 'high-throughput').",
            "statement_neg": "Prefer complete purpose-and-outcome closure ('通过…提升稳定性', '实现线上零漏报') over clipped bare action lines.",
            "vote": v_no_inflation,
            "bidirectional": True,
        },
        {
            "id": "P_KEEP_BULLET_SPLIT",
            "statement_pos": "Keep distinct workstreams in separate scannable bullets instead of merging into one run-on paragraph.",
            "statement_neg": "Consolidate related items into a single compact paragraph.",
            "vote": v_keep_bullet_split,
            "bidirectional": True,
        },
        {
            "id": "P_PRESERVE_NUMERIC_ANCHORS",
            "statement_pos": "Preserve concrete numbers, baselines, and sample sizes instead of abstracting them away.",
            "statement_neg": "Drop secondary numbers to keep prose lighter.",
            "vote": v_preserve_numeric_anchors,
            "bidirectional": True,
        },
        {
            "id": "P_PRESERVE_TECH_ANCHORS",
            "statement_pos": "Retain specific system/tool/protocol names instead of generic placeholders.",
            "statement_neg": "Simplify technical stack lists into higher-level summaries.",
            "vote": v_preserve_tech_anchors,
            "bidirectional": True,
        },
        {
            "id": "P_PRESERVE_EPISTEMIC_SCOPE",
            "statement_pos": "Preserve honest epistemic boundaries ('假说', 'proposal', '~', '未再出现') rather than inflating proposals into shipped claims.",
            "statement_neg": "State outcomes decisively without hedging qualifiers.",
            "vote": v_preserve_epistemic_scope,
            "bidirectional": True,
        },
        {
            "id": "P_RESTRAINED_BOLDING",
            "statement_pos": "Restrict bold emphasis to at most 1-2 decisive outcomes per item.",
            "statement_neg": "Highlight every key metric and phrase in bold for fast scanning.",
            "vote": v_prefer_restrained_bolding,
            "bidirectional": True,
        },
        {
            "id": "P_PREFER_CONCISE",
            "statement_pos": "Prefer tighter, lower-word-count phrasing when concrete facts remain intact.",
            "statement_neg": "Prefer fuller contextual explanation over terse compression.",
            "vote": v_prefer_concise,
            "bidirectional": True,
        },
        {
            "id": "P_ACTIVE_OWNERSHIP",
            "statement_pos": "Lead with concrete personal engineering actions rather than passive product blurbs.",
            "statement_neg": "Describe the project neutrally without forcing an action-verb opener.",
            "vote": v_active_ownership,
            "bidirectional": True,
        },
        {
            "id": "P_PLAIN_TOPIC_COLON",
            "statement_pos": "Use a plain 'Topic: details' colon hierarchy to separate summary from mechanism.",
            "statement_neg": "Flow directly with commas/semicolons instead of a topic-colon opener.",
            "vote": v_plain_topic_colon,
            "bidirectional": True,
        },
        {
            "id": "P_NO_META_ESSAY_OPENER",
            "statement_pos": "Cut meta-essay throat-clearing openers and enter technical facts directly.",
            "statement_neg": "Open with a brief human reflection before technical mechanics.",
            "vote": v_no_meta_essay_opener,
            "bidirectional": True,
        },
        {
            "id": "P_EXPLICIT_BOUNDARY",
            "statement_pos": "State explicit scope boundaries, trade-offs, and what a tool does NOT solve.",
            "statement_neg": "Focus prose strictly on capabilities and results without listing non-goals.",
            "vote": v_explicit_boundary,
            "bidirectional": True,
        },
        {
            "id": "P_VERIFIABLE_ARTIFACT_REF",
            "statement_pos": "Anchor outreach and claims with verifiable PR/issue numbers (#123) or direct links.",
            "statement_neg": "Keep outreach high-level without embedding specific PR/issue IDs.",
            "vote": v_verifiable_artifact_ref,
            "bidirectional": True,
        },
        {
            "id": "P_DIRECT_QUESTION_ASK",
            "statement_pos": "Close outreach with direct, concrete questions (direction, stack, or compensation).",
            "statement_neg": "Close outreach with an open-ended availability note rather than direct questions.",
            "vote": v_direct_question_ask,
            "bidirectional": True,
        },
    ]


PRINCIPLE_SPECS: list[dict[str, Any]] = _make_principle_specs()
_SPEC_BY_ID: dict[str, dict[str, Any]] = {s["id"]: s for s in PRINCIPLE_SPECS}

_USER_AVOID_CLAUSE_RE = re.compile(
    r"(?:别用|不用|避免|删掉|去掉|禁用|avoid|drop|ban)\s*([^;；\n。！!?？]{1,36})",
    re.IGNORECASE,
)
_USER_TERM_SPLIT_RE = re.compile(r"(?:和|与|及|或|、|,|，|/|\band\b|\bor\b|\s+)", re.IGNORECASE)


def _extract_user_term_principles(labels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mine explicit avoid-term cues from optional human reasons, splitting multi-term conjunctions."""
    seen: set[str] = set()
    extras: list[dict[str, Any]] = []
    for item in labels:
        reason = str(item.get("reason", ""))
        for m in _USER_AVOID_CLAUSE_RE.finditer(reason):
            raw_span = m.group(1).strip()
            parts = _USER_TERM_SPLIT_RE.split(raw_span)
            for part in parts:
                term = part.strip(" \t「」『』\"'‘’“”()（）[]")
                low = term.lower()
                if len(term) < 2 or len(term) > 20 or low in seen:
                    continue
                seen.add(low)
                is_en = bool(re.fullmatch(r"[A-Za-z0-9_-]+", term))

                def _mk_vote(t: str, en_flag: bool) -> Callable[[str, str], int]:
                    def _vote(a: str, b: str) -> int:
                        ha = 1 if _has_term(a, t, is_en=en_flag) else 0
                        hb = 1 if _has_term(b, t, is_en=en_flag) else 0
                        return _sign(hb - ha)
                    return _vote

                extras.append({
                    "id": f"USER_AVOID_{re.sub(r'[^A-Za-z0-9\u4e00-\u9fff]+', '_', term)}",
                    "statement_pos": f"Avoid author-flagged phrase '{term}'.",
                    "statement_neg": "",
                    "vote": _mk_vote(term, is_en),
                    "bidirectional": False,
                    "custom_term": term,
                    "custom_is_en": is_en,
                })
    return extras


def compute_strict_kappa(details: list[dict[str, Any]]) -> float:
    """Forced-choice Cohen's kappa that treats undecided ties (pred==0) as wrong predictions.

    Prevents abstention gaming: predicting 0 on minority-class items yields the exact same
    expected chance baseline p_e as guessing the wrong binary class, so abstaining can never
    inflate kappa above 0.0 on a majority-class guesser.
    """
    total = len(details)
    if total <= 0:
        return 0.0
    correct = sum(1 for d in details if d["pred"] == d["gold"])
    p_o = correct / total
    gold_1 = sum(1 for d in details if d["gold"] == 1) / total
    gold_2 = 1.0 - gold_1
    # Map any tie (pred == 0) to the opposite class (3 - gold) so ties carry zero kappa credit
    eff_pred_1_count = sum(
        1 for d in details if d["pred"] == 1 or (d["pred"] == 0 and d["gold"] == 2)
    )
    eff_pred_1 = eff_pred_1_count / total
    eff_pred_2 = 1.0 - eff_pred_1
    p_e = gold_1 * eff_pred_1 + gold_2 * eff_pred_2
    if (1.0 - p_e) <= 1e-9:
        return 1.0 if p_o >= 1.0 - 1e-9 else 0.0
    return round((p_o - p_e) / (1.0 - p_e), 4)


def _eval_rule_set_on_pairs(
    rules: list[dict[str, Any]],
    pairs: list[dict[str, Any]],
    labels_by_id: dict[str, int],
    *,
    vote_fns: dict[str, Callable[[str, str], int]],
) -> dict[str, Any]:
    """Score a weighted principle set on labeled A/B pairs (winner in {1, 2})."""
    correct = 0
    wrong = 0
    ties = 0
    details: list[dict[str, Any]] = []

    for p in pairs:
        pid = p["id"]
        if pid not in labels_by_id:
            continue
        gold = int(labels_by_id[pid])
        if gold not in (1, 2):
            continue
        a, b = p["candidate_1"], p["candidate_2"]
        score = 0.0
        fired: list[dict[str, Any]] = []
        for r in rules:
            raw_v = vote_fns[r["id"]](a, b)
            directed_v = raw_v * int(r["polarity"])
            if directed_v != 0:
                contrib = round(directed_v * float(r["weight"]), 4)
                score += contrib
                fired.append({"id": r["id"], "vote": directed_v, "weight": r["weight"]})

        if score > 1e-6:
            pred = 1
        elif score < -1e-6:
            pred = 2
        else:
            pred = 0

        if pred == 0:
            ties += 1
            outcome = "tie"
        elif pred == gold:
            correct += 1
            outcome = "correct"
        else:
            wrong += 1
            outcome = "wrong"

        details.append({
            "id": pid,
            "genre": p.get("genre", "resume"),
            "gold": gold,
            "pred": pred,
            "margin": round(score, 4),
            "outcome": outcome,
            "fired_principles": fired,
        })

    total = correct + wrong + ties
    decisive = correct + wrong
    strict_acc = round(correct / max(1, total), 4)
    half_tie_acc = round((correct + 0.5 * ties) / max(1, total), 4)
    decisive_acc = round(correct / max(1, decisive), 4) if decisive else 0.0
    kappa = compute_strict_kappa(details)

    return {
        "n": total,
        "correct": correct,
        "wrong": wrong,
        "ties": ties,
        "strict_accuracy": strict_acc,
        "half_tie_accuracy": half_tie_acc,
        "decisive_accuracy": decisive_acc,
        "cohens_kappa": kappa,
        "sign_test_p": exact_two_sided_sign_p(correct, wrong),
        "details": details,
    }


def _fit_single_spec(
    spec: dict[str, Any],
    pairs: list[dict[str, Any]],
    labels_by_id: dict[str, int],
    *,
    min_precision: float,
) -> dict[str, Any] | None:
    """Fit polarity and Laplace log-odds weight of one candidate spec strictly on the given pairs."""
    polarities = (1, -1) if spec["bidirectional"] else (1,)
    best: dict[str, Any] | None = None
    for pol in polarities:
        c_ok = c_err = 0
        for p in pairs:
            gold = labels_by_id[p["id"]]
            v = spec["vote"](p["candidate_1"], p["candidate_2"]) * pol
            if v == 0:
                continue
            pred = 1 if v > 0 else 2
            if pred == gold:
                c_ok += 1
            else:
                c_err += 1
        cov = c_ok + c_err
        if cov == 0:
            continue
        prec = c_ok / cov
        if prec < min_precision or c_ok <= c_err:
            continue
        weight = round(max(0.25, math.log((c_ok + 1.0) / (c_err + 1.0))), 4)
        cand = {
            "id": spec["id"],
            "polarity": pol,
            "weight": weight,
            "statement": spec["statement_pos"] if pol == 1 else spec["statement_neg"],
            "train_correct": c_ok,
            "train_wrong": c_err,
            "train_coverage": cov,
            "train_precision": round(prec, 4),
        }
        if "custom_term" in spec:
            cand["custom_term"] = spec["custom_term"]
            cand["custom_is_en"] = spec["custom_is_en"]
        if best is None or (cand["train_correct"] - cand["train_wrong"], cand["train_precision"]) > (
            best["train_correct"] - best["train_wrong"],
            best["train_precision"],
        ):
            best = cand
    return best


def _true_loocv_eval(
    spec_ids: list[str],
    active_pairs: list[dict[str, Any]],
    labels_by_id: dict[str, int],
    *,
    spec_by_id: dict[str, dict[str, Any]],
    min_precision: float,
) -> dict[str, Any]:
    """True out-of-fold Leave-One-Out Cross-Validation: re-fits polarity & weights on N-1 pairs each fold."""
    n = len(active_pairs)
    if n <= 1:
        return {"n": n, "correct": 0, "wrong": 0, "ties": n, "strict_accuracy": 0.0, "half_tie_accuracy": 0.5, "cohens_kappa": 0.0}

    oof_details: list[dict[str, Any]] = []
    correct = wrong = ties = 0
    for hold_idx in range(n):
        fold_train = active_pairs[:hold_idx] + active_pairs[hold_idx + 1 :]
        held_pair = active_pairs[hold_idx]
        gold = labels_by_id[held_pair["id"]]

        score = 0.0
        for sid in spec_ids:
            spec = spec_by_id[sid]
            fitted = _fit_single_spec(spec, fold_train, labels_by_id, min_precision=min_precision)
            if fitted is None:
                continue
            raw_v = spec["vote"](held_pair["candidate_1"], held_pair["candidate_2"])
            score += raw_v * int(fitted["polarity"]) * float(fitted["weight"])

        if score > 1e-6:
            pred = 1
        elif score < -1e-6:
            pred = 2
        else:
            pred = 0

        if pred == 0:
            ties += 1
        elif pred == gold:
            correct += 1
        else:
            wrong += 1
        oof_details.append({"id": held_pair["id"], "gold": gold, "pred": pred})

    return {
        "n": n,
        "correct": correct,
        "wrong": wrong,
        "ties": ties,
        "strict_accuracy": round(correct / n, 4),
        "half_tie_accuracy": round((correct + 0.5 * ties) / n, 4),
        "cohens_kappa": compute_strict_kappa(oof_details),
    }


def induce_principles(
    train_pairs: list[dict[str, Any]],
    train_labels: list[dict[str, Any]],
    *,
    max_principles: int = 8,
    min_precision: float = 0.65,
) -> dict[str, Any]:
    """Induce and true-LOOCV-prune executable principles strictly from labeled training pairs.

    Never touches holdout data. Re-fits weights on N-1 folds during Leave-One-Out Cross-Validation
    so single-pair accidental rules are pruned unless explicitly stated by the user in `reason`.
    """
    labels_by_id = {str(x["id"]): int(x["winner"]) for x in train_labels if int(x.get("winner", 0)) in (1, 2)}
    active_pairs = [p for p in train_pairs if p["id"] in labels_by_id]
    if not active_pairs:
        raise ValueError("No matching labeled training pairs with winner in {1, 2}.")

    user_extras = _extract_user_term_principles(train_labels)
    all_specs = list(PRINCIPLE_SPECS) + user_extras
    spec_by_id = {s["id"]: s for s in all_specs}
    vote_fns = {s["id"]: s["vote"] for s in all_specs}

    candidates: list[dict[str, Any]] = []
    for spec in all_specs:
        fitted = _fit_single_spec(spec, active_pairs, labels_by_id, min_precision=min_precision)
        if fitted is not None:
            candidates.append(fitted)

    candidates.sort(
        key=lambda r: (r["train_correct"] - r["train_wrong"], r["train_precision"], r["train_coverage"], r["id"]),
        reverse=True,
    )

    # Greedy forward selection up to max_principles guided by (train net margin, LOOCV net margin, fewer ties)
    selected: list[dict[str, Any]] = []
    remaining = list(candidates)

    def _combined_obj(rset: list[dict[str, Any]]) -> tuple[int, int, float, int]:
        sids = [r["id"] for r in rset]
        oof = _true_loocv_eval(sids, active_pairs, labels_by_id, spec_by_id=spec_by_id, min_precision=min_precision)
        tr = _eval_rule_set_on_pairs(rset, active_pairs, labels_by_id, vote_fns=vote_fns)
        # Disallow adding a rule that increases out-of-fold errors while rewarding orthogonal pair coverage
        return (-oof["wrong"], tr["correct"] - tr["wrong"], oof["half_tie_accuracy"], -tr["ties"])

    cur_obj = (-999, -999, -1.0, -999)
    while remaining and len(selected) < max_principles:
        best_idx = -1
        best_next_obj = cur_obj
        for idx, cand in enumerate(remaining):
            trial = selected + [cand]
            obj = _combined_obj(trial)
            if obj > best_next_obj:
                best_next_obj = obj
                best_idx = idx
        if best_idx < 0:
            break
        selected.append(remaining.pop(best_idx))
        cur_obj = best_next_obj

    # Always retain explicit user-authored avoid rules that achieved 100% precision on train
    selected_ids = {r["id"] for r in selected}
    for cand in candidates:
        if "custom_term" in cand and cand["train_wrong"] == 0 and cand["id"] not in selected_ids:
            selected.append(cand)
            selected_ids.add(cand["id"])

    # True out-of-fold LOOCV backward pruning:
    # Prune any rule that (a) hurts OOF generalization, OR (b) is redundant (removing it neither lowers OOF score
    # nor leaves an orthogonal training pair unexplained as a 0-tie).
    pruned_out: list[dict[str, Any]] = []
    if len(selected) > 1:
        def _prune_metrics(rset: list[dict[str, Any]]) -> tuple[int, float, int]:
            sids = [r["id"] for r in rset]
            oof = _true_loocv_eval(sids, active_pairs, labels_by_id, spec_by_id=spec_by_id, min_precision=min_precision)
            tr = _eval_rule_set_on_pairs(rset, active_pairs, labels_by_id, vote_fns=vote_fns)
            return (oof["correct"] - oof["wrong"], oof["half_tie_accuracy"], tr["correct"] - tr["wrong"])

        changed = True
        while changed and len(selected) > 1:
            changed = False
            base_m = _prune_metrics(selected)
            for idx in range(len(selected) - 1, -1, -1):
                if "custom_term" in selected[idx] and selected[idx]["train_wrong"] == 0:
                    continue
                reduced = selected[:idx] + selected[idx + 1 :]
                if not reduced:
                    continue
                red_m = _prune_metrics(reduced)
                # Drop if reduced set has strictly better OOF net margin, OR equal OOF AND equal train net margin (pure redundancy)
                if red_m[0] > base_m[0] or (red_m[0] == base_m[0] and red_m[1] >= base_m[1] and red_m[2] >= base_m[2]):
                    dropped = selected.pop(idx)
                    dropped["prune_reason"] = "Pruned by true out-of-fold LOOCV (redundant or increased OOF error)."
                    pruned_out.append(dropped)
                    changed = True
                    break

    train_eval = _eval_rule_set_on_pairs(selected, active_pairs, labels_by_id, vote_fns=vote_fns)
    loocv_eval = _true_loocv_eval(
        [r["id"] for r in selected],
        active_pairs,
        labels_by_id,
        spec_by_id=spec_by_id,
        min_precision=min_precision,
    )
    return {
        "schema_version": "1.1",
        "train_n": len(active_pairs),
        "principles": selected,
        "pruned_candidates": pruned_out,
        "all_passing_candidates_count": len(candidates),
        "train_metrics": {
            "correct": train_eval["correct"],
            "wrong": train_eval["wrong"],
            "ties": train_eval["ties"],
            "strict_accuracy": train_eval["strict_accuracy"],
            "cohens_kappa": train_eval["cohens_kappa"],
        },
        "loocv_metrics": loocv_eval,
    }


def _build_vote_fns_from_compiled(principles: list[dict[str, Any]]) -> dict[str, Callable[[str, str], int]]:
    fns: dict[str, Callable[[str, str], int]] = {s["id"]: s["vote"] for s in PRINCIPLE_SPECS}
    for r in principles:
        if r["id"] not in fns and "custom_term" in r:
            term = str(r["custom_term"])
            en_flag = bool(r.get("custom_is_en", False))

            def _mk(t: str, flag: bool) -> Callable[[str, str], int]:
                def _vote(a: str, b: str) -> int:
                    ha = 1 if _has_term(a, t, is_en=flag) else 0
                    hb = 1 if _has_term(b, t, is_en=flag) else 0
                    return _sign(hb - ha)
                return _vote

            fns[r["id"]] = _mk(term, en_flag)
    return fns


def score_pair_with_principles(
    compiled: dict[str, Any],
    candidate_1: str,
    candidate_2: str,
) -> dict[str, Any]:
    """Compare two drafts using a compiled personal principle set (returns winner in {1, 2, 0})."""
    principles = list(compiled.get("principles", []))
    vote_fns = _build_vote_fns_from_compiled(principles)
    score = 0.0
    fired: list[dict[str, Any]] = []
    for r in principles:
        fn = vote_fns.get(r["id"])
        if fn is None:
            continue
        directed = fn(candidate_1, candidate_2) * int(r["polarity"])
        if directed != 0:
            contrib = round(directed * float(r["weight"]), 4)
            score += contrib
            fired.append({"id": r["id"], "vote": directed, "weight": r["weight"], "statement": r["statement"]})
    winner = 1 if score > 1e-6 else (2 if score < -1e-6 else 0)
    return {
        "winner": winner,
        "margin": round(score, 4),
        "fired_principles": fired,
    }


def apply_principles_to_bundle(
    compiled: dict[str, Any],
    bundle_dir: Path,
    *,
    eval_result: dict[str, Any] | None = None,
) -> Path:
    """Persist compiled principles into .replica/normative_principles.json for pack & diff integration."""
    bundle_dir.mkdir(parents=True, exist_ok=True)
    payload = dict(compiled)
    if eval_result is not None:
        payload["holdout_verified"] = bool(eval_result.get("gate_passed", False))
        payload["holdout_metrics"] = eval_result.get("holdout_metrics")
    target = bundle_dir / "normative_principles.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def load_bundle_principles(bundle_dir: Path | None) -> dict[str, Any] | None:
    """Load .replica/normative_principles.json if present."""
    if bundle_dir is None:
        return None
    p = bundle_dir / "normative_principles.json"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def evaluate_induced_principles(
    compiled: dict[str, Any],
    holdout_pairs: list[dict[str, Any]],
    holdout_labels: list[dict[str, Any]],
    *,
    min_accuracy: float = 0.80,
    min_kappa: float = 0.60,
) -> dict[str, Any]:
    """Evaluate a frozen compiled principle set ONCE on a sealed holdout set."""
    principles = list(compiled.get("principles", []))
    labels_by_id = {str(x["id"]): int(x["winner"]) for x in holdout_labels if int(x.get("winner", 0)) in (1, 2)}
    vote_fns = _build_vote_fns_from_compiled(principles)

    ev = _eval_rule_set_on_pairs(principles, holdout_pairs, labels_by_id, vote_fns=vote_fns)
    gate_passed = ev["strict_accuracy"] >= min_accuracy and ev["cohens_kappa"] >= min_kappa

    ablation: list[dict[str, Any]] = []
    for idx, r in enumerate(principles):
        without = principles[:idx] + principles[idx + 1 :]
        ev_wo = _eval_rule_set_on_pairs(without, holdout_pairs, labels_by_id, vote_fns=vote_fns)
        ablation.append({
            "id": r["id"],
            "statement": r["statement"],
            "accuracy_without": ev_wo["strict_accuracy"],
            "delta_accuracy_if_removed": round(ev_wo["strict_accuracy"] - ev["strict_accuracy"], 4),
            "helpful_on_holdout": ev_wo["strict_accuracy"] < ev["strict_accuracy"],
        })

    return {
        "gate_passed": gate_passed,
        "thresholds": {"min_accuracy": min_accuracy, "min_kappa": min_kappa},
        "holdout_metrics": {
            "n": ev["n"],
            "correct": ev["correct"],
            "wrong": ev["wrong"],
            "ties": ev["ties"],
            "strict_accuracy": ev["strict_accuracy"],
            "half_tie_accuracy": ev["half_tie_accuracy"],
            "decisive_accuracy": ev["decisive_accuracy"],
            "cohens_kappa": ev["cohens_kappa"],
            "sign_test_p": ev["sign_test_p"],
        },
        "ablation_diagnostics": ablation,
        "details": ev["details"],
    }


def render_human_ballot_markdown(
    pairs: list[dict[str, Any]],
    *,
    title: str = "Replica v0.5 Phase 3 — 10-Pair Human Boundary Ballot (< 2 min)",
) -> str:
    """Render a clean, low-friction, zero-hint human A/B ballot."""
    ex1 = pairs[0]["id"] if pairs else "T01"
    ex2 = pairs[1]["id"] if len(pairs) > 1 else "T02"
    lines = [
        f"# {title}",
        "",
        "> 每题两段文本描述**同一件事**，均已剔除明显低级 AI 废话，只保留真实表达取舍。",
        f"> 凭直觉选你更认可的一版即可：`{ex1}: 1`, `{ex2}: 2 (理由可选，5字以内)` —— 共 {len(pairs)} 题。",
        "",
    ]
    for p in pairs:
        genre = p.get("genre", "resume")
        lang = str(p.get("lang", "zh")).upper()
        lines.append(f"## {p['id']} (`{genre}` · `{lang}`)")
        lines.append("")
        lines.append("**[1]**")
        lines.append(p["candidate_1"])
        lines.append("")
        lines.append("**[2]**")
        lines.append(p["candidate_2"])
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def format_induction_report_markdown(compiled: dict[str, Any], eval_result: dict[str, Any] | None = None) -> str:
    """Render induced principles, true LOOCV metrics, and optional sealed holdout evaluation as Markdown."""
    oof = compiled.get("loocv_metrics", {})
    oof_str = (
        f" | **True Out-of-Fold LOOCV**: `{oof.get('strict_accuracy', 0.0)*100:.1f}%` (`{oof.get('correct', 0)}W/{oof.get('wrong', 0)}L/{oof.get('ties', 0)}T`, `kappa = {oof.get('cohens_kappa', 0.0)}`)"
        if oof
        else ""
    )
    lines = [
        "# Replica v0.5 Induced Normative Principles",
        "",
        f"- **Training Pairs**: `{compiled['train_n']}` | **Surviving Principles**: `{len(compiled['principles'])}` | **LOOCV-Pruned**: `{len(compiled.get('pruned_candidates', []))}`",
        f"- **In-Sample Train**: `{compiled['train_metrics']['strict_accuracy']*100:.1f}%` (`kappa = {compiled['train_metrics']['cohens_kappa']}`){oof_str}",
        "",
        "## Surviving Principles",
        "",
        "| ID | Weight | Train Precision | Statement |",
        "| :--- | :---: | :---: | :--- |",
    ]
    for r in compiled["principles"]:
        lines.append(
            f"| `{r['id']}` | `{r['weight']:.2f}` | `{r['train_correct']}/{r['train_coverage']}` ({r['train_precision']*100:.0f}%) | {r['statement']} |"
        )
    if eval_result is not None:
        hm = eval_result["holdout_metrics"]
        status = "PASS" if eval_result["gate_passed"] else "FAIL"
        lines.extend([
            "",
            "## Sealed Holdout Gate",
            "",
            f"- **Gate Status**: **`{status}`** (requires strict accuracy `>= {eval_result['thresholds']['min_accuracy']*100:.0f}%` and `kappa >= {eval_result['thresholds']['min_kappa']:.2f}`)",
            f"- **Holdout Score**: `{hm['strict_accuracy']*100:.1f}%` (`{hm['correct']}W / {hm['wrong']}L / {hm['ties']}T`, `kappa = {hm['cohens_kappa']}`, exact sign-test `p = {hm['sign_test_p']}`)",
        ])
    return "\n".join(lines)

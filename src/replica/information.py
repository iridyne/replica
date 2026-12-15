"""Inspectable prose taste, personal log-odds surprisal, and verifiable-anchor rubric (stdlib-only).

Combines three transparent, reproducible signals:
1. Dirichlet-smoothed Personal Log-Odds Surprisal (Monroe et al., 2008 "Fighting Words") comparing
   an inspectable heuristic AI-prose prior table against the author's real corpus term rates.
2. Verifiable Anchor Density & Signal-to-Fluff Ratio (SFR) separating concrete verifiable evidence
   (numbers/deltas, PR/issue refs, URLs, standard technical identifiers) from zero-entropy hype tokens.
3. Unanchored Claim Risk flagging high-intensity ownership/boast clauses lacking any anchor in
   the same or adjacent sentence.

Note: Prior weights and the 0..100 composite are inspectable engineering rubrics (not empirical
posteriors) and are intended for Before -> After revision comparisons alongside human review.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from .linter import DEFAULT_BUZZWORDS, DEFAULT_MANNERED_JARGON, mask_protected_spans
from .stylometry import effective_sentence_units, profile_texts, split_sentences

_EMAIL_HEADER_KEY_RE = re.compile(r"^(?:收件人|主题|发件人|抄送|附件|To|Subject|From|Cc)[：:]")

# Reference AI-prose prior weights (relative frequency per 10k chars observed in LLM drafts)
_AI_PRIOR_WEIGHTS: dict[str, float] = {
    **{term: 4.5 for term in DEFAULT_BUZZWORDS},
    **{term: 3.0 for term in DEFAULT_MANNERED_JARGON},
    "值得注意的是": 6.0,
    "综上所述": 6.0,
    "不仅如此": 5.0,
    "顺颂商祺": 5.0,
    "期待进一步": 4.5,
    "显著提升": 5.0,
    "大幅提升": 4.5,
    "深度融合": 4.5,
    "全面提升": 4.5,
    "核心竞争力": 4.0,
    "保驾护航": 5.0,
    "更稳的做法": 4.5,
    "更稳妥的做法": 4.5,
    "更优解": 4.0,
    "管用": 3.5,
    "红线": 3.5,
    "差异评论": 5.5,
    "API 契约": 5.0,
    "接口契约": 5.0,
    "交卷契约": 6.0,
    "证据底稿": 5.5,
    "一页结论": 5.0,
    "人工确认卡点": 5.5,
    "确认卡点": 5.0,
    "慢而随机": 5.0,
    "delve": 5.0,
    "seamlessly": 5.0,
    "comprehensive": 4.0,
    "transformative": 5.0,
    "leverage": 3.5,
    "tapestry": 6.0,
    "robust": 3.0,
    "streamline": 4.0,
    "pivotal": 4.5,
    "testament": 5.0,
    "fast-paced": 5.0,
}

# Zero-entropy filler / unverifiable hype modifiers (carry near-zero factual bits)
_FLUFF_TERMS: tuple[str, ...] = tuple(
    dict.fromkeys(
        list(DEFAULT_BUZZWORDS)
        + [
            "显著", "大幅", "深度", "全面", "极致", "全方位", "高质量", "高水准",
            "核心竞争力", "保驾护航", "卓有成效", "稳步推进", "持续优化", "充分验证",
            "seamlessly", "transformative", "comprehensive", "cutting-edge",
            "world-class", "revolutionary", "robust", "streamline", "synergy", "delve",
        ]
    )
)

# Externally verifiable / concrete factual anchors
_URL_ANCHOR_RE = re.compile(r"https?://[^\s<>\"'()（）\[\]【】，。；！？、]+")
_REF_ANCHOR_RE = re.compile(
    r"(?:(?:PR|Issue|RFC|CVE|arXiv)\s*[#:：]?\s*[\w.-]+|#[0-9]{2,6}\b|[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+#[0-9]+)",
    re.IGNORECASE,
)
_METRIC_ANCHOR_RE = re.compile(
    r"(?<!\w)(?:[<>≈~±]?\d+(?:\.\d+)?(?:\s*(?:%|ms|s|min|m|h|k|M|B|GB|MB|KB|bp|QPS|x|倍|万|次|项|条|篇|个|分钟|小时|秒|天|年))|\d+(?:\.\d+)?\s*(?:->|→|降至|降到|提至|升至)\s*\d+(?:\.\d+)?|(?:d|r|p)\s*[=≈<>]\s*\d+(?:\.\d+)?|\bexit\s+\d+\b)",
    re.IGNORECASE,
)
_TECH_ID_ANCHOR_RE = re.compile(
    r"(?:`[^`\n]{2,40}`|\b(?:Python|TypeScript|JavaScript|Rust|Go|SQL|SQLite|PostgreSQL|Redis|FastAPI|React|Vue3?|Node\.js|Playwright|Databricks|Delta Lake|Docker|Podman|Linux|systemd|OAuth|HTTP\s*\d{3}|AST|JSON Schema|MCP|RAG|SSH|CI|SHA-256|ETag|PostToolUse|Hook)\b|[A-Za-z0-9_/-]+\.(?:py|ts|tsx|js|go|rs|toml|json|sql|yml|yaml|sh|typ|ics|eml|md)\b)",
    re.IGNORECASE,
)

# Grandiose self-boast / self-coined architecture cues that collapse credibility without external anchors
_BOAST_CLAIM_RE = re.compile(
    r"(?:独立(?:设计|主导|研发|构建|打造)|从\s*0\s*到\s*1|自研|搭建了|构建了|实现了)"
    r"[^，。；\n]{0,24}"
    r"(?:守卫|中台|引擎|控制面|体系|架构|矩阵|闭环|底座|范式|平台|系统|护城河)",
)
_SELF_COINED_SYSTEM_RE = re.compile(
    r"(?:三道守卫|五层架构|多维矩阵|全链路闭环|自进化系统|自治系统|控制面底座|黄金漏斗|核心抓手)"
)
_EN_BOAST_CLAIM_RE = re.compile(
    r"\b(?:architected|spearheaded|pioneered|revolutionized|engineered)\b[^.\n]{0,50}\b(?:platform|framework|architecture|engine|ecosystem|paradigm|pipeline)\b",
    re.IGNORECASE,
)


def _strip_email_header_block(text: str) -> str:
    lines = text.lstrip("\ufeff").splitlines()
    for idx, line in enumerate(lines[:10]):
        if line.strip() == "---" and any(_EMAIL_HEADER_KEY_RE.match(prev.strip()) for prev in lines[:idx]):
            return "\n".join(lines[idx + 1 :]).strip()
    return text.strip()


def _count_term(text: str, term: str) -> int:
    if term.isascii():
        return len(re.findall(rf"\b{re.escape(term)}\b", text, flags=re.IGNORECASE))
    return text.count(term)


def compute_personal_log_odds(
    text: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
    alpha: float = 0.25,
) -> dict[str, Any]:
    """Compute Dirichlet-smoothed log2 rate ratio (bits) of AI-prior terms against the author's corpus.

    Both AI reference rates and personal corpus rates are normalized to the same 10,000-char denominator:
        delta(w) = log2((r_AI(w) + alpha) / (r_author(w) + alpha))
    Positive bits mean the term is far more typical of AI prose than of this author's own corpus;
    <= 0 means the author genuinely uses this term at or above the AI prior rate (zero penalty).
    """
    masked = mask_protected_spans(text, mask_quotes=True)
    nws = max(1, len(re.sub(r"\s+", "", masked)))

    has_personal = bool(personal_term_counts is not None and personal_corpus_chars >= 5000)
    author_units = max(0.5, personal_corpus_chars / 10000.0) if has_personal else 1.0

    term_details: list[dict[str, Any]] = []
    total_bits = 0.0

    for term, ai_rate_10k in _AI_PRIOR_WEIGHTS.items():
        hits = _count_term(masked, term)
        if hits <= 0:
            continue
        if has_personal and personal_term_counts is not None:
            author_cnt = float(personal_term_counts.get(term, 0))
            author_rate_10k = author_cnt / author_units
        else:
            author_cnt = -1.0
            author_rate_10k = 0.35

        log2_ratio = math.log2((ai_rate_10k + alpha) / (author_rate_10k + alpha))
        if log2_ratio > 0:
            contrib = round(hits * log2_ratio, 3)
            total_bits += contrib
            term_details.append(
                {
                    "term": term,
                    "hits": hits,
                    "author_corpus_hits": int(author_cnt) if author_cnt >= 0 else None,
                    "surprisal_bits": round(log2_ratio, 3),
                    "total_bits": contrib,
                }
            )

    term_details.sort(key=lambda item: (-item["total_bits"], item["term"]))
    bits_per_100 = round(total_bits * 100.0 / nws, 3)
    return {
        "personalized": has_personal,
        "total_surprisal_bits": round(total_bits, 3),
        "foreign_surprisal_bits_per_100c": bits_per_100,
        "top_foreign_terms": term_details[:10],
    }


def detect_unanchored_claims(text: str) -> list[dict[str, Any]]:
    """Flag sentences making strong self-boast / coined-architecture claims without nearby external anchors.

    Uses paragraph-adjacent sentence proximity so a genuine claim in sentence i followed immediately
    by a GitHub PR/URL/metric in sentence i+1 is not false-flagged, while self-coined labels
    ('三道守卫', '自进化系统') are always flagged unconditionally.
    """
    masked = mask_protected_spans(text, mask_quotes=False)
    findings: list[dict[str, Any]] = []

    def _has_external_anchor(seg: str) -> bool:
        return bool(
            _URL_ANCHOR_RE.search(seg)
            or _REF_ANCHOR_RE.search(seg)
            or _METRIC_ANCHOR_RE.search(seg)
            or _TECH_ID_ANCHOR_RE.search(seg)
        )

    for para in re.split(r"\n\s*\n", masked):
        sents = split_sentences(para, min_non_ws=6)
        for idx, sent in enumerate(sents):
            is_coined = bool(_SELF_COINED_SYSTEM_RE.search(sent))
            has_boast = bool(
                _BOAST_CLAIM_RE.search(sent)
                or is_coined
                or _EN_BOAST_CLAIM_RE.search(sent)
            )
            if not has_boast:
                continue
            self_anchored = _has_external_anchor(sent)
            neighbor_anchored = (
                (idx > 0 and _has_external_anchor(sents[idx - 1]))
                or (idx + 1 < len(sents) and _has_external_anchor(sents[idx + 1]))
            )
            has_anchor = self_anchored or neighbor_anchored
            if not has_anchor or is_coined:
                findings.append(
                    {
                        "sentence": sent[:160],
                        "has_external_anchor": has_anchor,
                        "self_coined_hit": is_coined,
                        "reason": (
                            "Self-coined architecture label cannot be calibrated by an external reader; replace with a standard technical mechanism + verifiable artifact."
                            if is_coined
                            else "High-intensity ownership/architecture claim carries zero verifiable anchor in this or adjacent sentences."
                        ),
                    }
                )
    return findings


def score_information_taste(
    text: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
    reference_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a complete quantitative taste & information-density scorecard for any prose draft."""
    body = _strip_email_header_block(text)
    masked = mask_protected_spans(body, mask_quotes=True)
    nws = max(1, len(re.sub(r"\s+", "", body)))
    eff_units = max(1.0, effective_sentence_units(body))

    urls = _URL_ANCHOR_RE.findall(body)
    refs = _REF_ANCHOR_RE.findall(body)
    metrics = _METRIC_ANCHOR_RE.findall(body)
    tech_ids = _TECH_ID_ANCHOR_RE.findall(body)
    anchor_count = len(urls) + len(refs) + len(metrics) + len(tech_ids)

    fluff_hits: list[str] = []
    for term in _FLUFF_TERMS:
        cnt = _count_term(masked, term)
        if cnt > 0:
            fluff_hits.extend([term] * cnt)
    fluff_count = len(fluff_hits)

    surprisal = compute_personal_log_odds(
        body,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
    )
    unanchored = detect_unanchored_claims(body)
    sfr = round((anchor_count + 1.0) / (fluff_count + 1.0), 3)
    anchors_per_100 = round(anchor_count * 100.0 / eff_units, 2)
    fluff_per_100 = round(fluff_count * 100.0 / eff_units, 2)

    # Composite 0..100 Taste & Signal Index (higher = denser verifiable facts, lower foreign surprisal & zero unanchored boasts)
    # Bounded, interpretable, strictly monotonic in each mathematical component:
    anchor_bonus = min(35.0, anchors_per_100 * 10.0)
    surprisal_penalty = min(40.0, surprisal["foreign_surprisal_bits_per_100c"] * 4.5)
    fluff_penalty = min(25.0, fluff_per_100 * 8.0)
    unanchored_penalty = min(30.0, len(unanchored) * 15.0)
    composite = round(max(0.0, min(100.0, 65.0 + anchor_bonus - surprisal_penalty - fluff_penalty - unanchored_penalty)), 1)

    prof = profile_texts([body])
    out: dict[str, Any] = {
        "non_ws_chars": nws,
        "taste_signal_index": composite,
        "verifiable_anchors": {
            "total": anchor_count,
            "per_100_chars": anchors_per_100,
            "urls": len(urls),
            "refs": len(refs),
            "metrics": len(metrics),
            "tech_ids": len(tech_ids),
        },
        "fluff": {
            "total": fluff_count,
            "per_100_chars": fluff_per_100,
            "terms": sorted(set(fluff_hits)),
        },
        "signal_to_fluff_ratio": sfr,
        "personal_log_odds": surprisal,
        "unanchored_claims": unanchored,
        "discourse_l2": prof["discourse_l2"],
        "stance_l3": prof["stance_l3"],
    }
    if reference_profile:
        from .stylometry import cadence_distance

        out["holdout_cadence_distance"] = cadence_distance(prof, reference_profile)
    return out


def compare_before_after_taste(
    before_text: str,
    after_text: str,
    *,
    personal_term_counts: dict[str, int] | None = None,
    personal_corpus_chars: int = 0,
    reference_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Quantify exact mathematical gain across a human/Replica revision (Before -> After)."""
    b = score_information_taste(
        before_text,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
        reference_profile=reference_profile,
    )
    a = score_information_taste(
        after_text,
        personal_term_counts=personal_term_counts,
        personal_corpus_chars=personal_corpus_chars,
        reference_profile=reference_profile,
    )
    return {
        "before": b,
        "after": a,
        "delta": {
            "taste_signal_index": round(a["taste_signal_index"] - b["taste_signal_index"], 1),
            "signal_to_fluff_ratio": round(a["signal_to_fluff_ratio"] - b["signal_to_fluff_ratio"], 3),
            "foreign_surprisal_bits_per_100c": round(
                a["personal_log_odds"]["foreign_surprisal_bits_per_100c"]
                - b["personal_log_odds"]["foreign_surprisal_bits_per_100c"],
                3,
            ),
            "unanchored_claims": len(a["unanchored_claims"]) - len(b["unanchored_claims"]),
            "verifiable_anchors": a["verifiable_anchors"]["total"] - b["verifiable_anchors"]["total"],
        },
    }


def format_taste_score_markdown(score: dict[str, Any], label: str = "Draft") -> str:
    """Render a compact human-readable Markdown scorecard."""
    lo = score["personal_log_odds"]
    va = score["verifiable_anchors"]
    fl = score["fluff"]
    lines = [
        f"# Replica Information & Taste Scorecard: {label}",
        "",
        "These are heuristics, not authorship probabilities or author approval. Check factual support, style and personal vocabulary separately.",
        f"- **Taste & Signal Index**: `{score['taste_signal_index']} / 100` (`{score['non_ws_chars']}` non-ws chars)",
        f"- **Signal-to-Fluff Ratio (SFR)**: `{score['signal_to_fluff_ratio']}x` (verifiable anchors `{va['total']}` [{va['per_100_chars']}/100c] vs fluff `{fl['total']}` [{fl['per_100_chars']}/100c])",
        f"- **Personal Log-Odds Surprisal (`Δ_LO`)**: `{lo['foreign_surprisal_bits_per_100c']} bits/100c` (total `{lo['total_surprisal_bits']} bits`, personalized=`{lo['personalized']}`)",
        f"- **Unanchored Claim Bombs**: `{len(score['unanchored_claims'])}`",
    ]
    if "holdout_cadence_distance" in score:
        lines.append(f"- **Holdout Cadence Distance (↓)**: `{score['holdout_cadence_distance']}`")
    if lo["top_foreign_terms"]:
        top_str = ", ".join(f"`{t['term']}` (+{t['surprisal_bits']}b)" for t in lo["top_foreign_terms"][:6])
        lines.append(f"- **Terms to compare with author usage**: {top_str}")
    if score["unanchored_claims"]:
        lines.append("")
        lines.append("## Unanchored Claims Flagged")
        for item in score["unanchored_claims"]:
            lines.append(f"- `{item['sentence']}` — {item['reason']}")
    return "\n".join(lines)

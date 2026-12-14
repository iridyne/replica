"""Corpus-to-voice-card and TOML configuration compiler (stdlib-only, zero dependencies)."""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from pathlib import Path

from .information import detect_unanchored_claims
from .linter import (
    DEFAULT_BUZZWORDS,
    DEFAULT_MANNERED_JARGON,
    LAYER0_RULE_IDS,
    REGISTER_L1_LIMITS,
    check_privacy,
    detect_layer0_issues,
    lint_text,
    load_privacy_config,
)
from .media import (
    INPUT_MEDIUM_PROFILES,
    detect_asr_spoken_noise,
    get_output_scene_spec,
    infer_input_medium,
)
from .stylometry import parse_corpus_file, profile_texts

_SUPPORTED_SUFFIXES = frozenset({".md", ".txt", ".html", ".htm", ".jsonl", ".json", ".eml", ".mbox"})
_SKIP_DIRS = frozenset({"__pycache__", "node_modules"})

_YAML_FRONTMATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*(?:\n|$)", re.DOTALL)
_EMAIL_HEADER_KEY_RE = re.compile(r"^(?:收件人|主题|发件人|抄送|To|Subject|From)[：:]")
_EMAIL_GREETING_RE = re.compile(
    r"(?:^|\n)\s*(?:您好|你好|祝好|期望进一步|感谢抽空|(?:Hi|Hello|Hey|Dear)(?:[\s,，:]|$)|Best,|Regards,)"
)
_NOTES_CUE_RE = re.compile(r"(?:感觉|觉得|好像|说实话|其实|今天|昨晚|刚发现|反思)")
_PII_RE = re.compile(
    r"(?:(?<!\d)1[3-9]\d{9}(?!\d)|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})"
)
_SEVERE_TRACK_B = frozenset(
    {
        "zh-buzzword-cluster",
        "zh-unprompted-negation",
        "zh-throat-clearing",
        "zh-colon-label-opener",
        "zh-moralizing-closer",
        "zh-essay-enum-scaffold",
        "zh-fake-tradeoff",
        "zh-narrator-signpost",
        "zh-light-verb-padding",
        "zh-translationese-shell",
        "zh-dangling-preposition-clause",
        "zh-subject-verb-mismatch",
        "zh-translationese-calque",
        "zh-self-deprecating-disclaimer",
        "en-ai-antithesis",
        "en-ste-hollow-verb",
    }
)
_AI_FORMAL_EXEMPLAR_RE = re.compile(
    r"(?:期待约一个\s*\d+\s*分钟初聊"
    r"|期待进一步(?:沟通|交流)"
    r"|期待您的(?:回复|进一步)"
    r"|顺颂商祺|此致敬礼|恭候佳音|感谢您的宝贵时间"
    r"|非常契合|深感共鸣|向您自荐"
    r"|^\s*\d+[.、]\s*[^\n。！？]{3,28}[：:]\s*$)",
    re.MULTILINE,
)
_PRIVATE_FINANCE_RE = re.compile(
    r"(?:(?:\d+(?:\.\d+)?\s*(?:多)?(?:万|千|k|K)?\s*(?:美元|美金|RMB|人民币|USD|CNY))"
    r"|(?:存款|房贷|负债|爆金币|祝我好运))",
    re.IGNORECASE,
)


def _strip_doc_metadata(raw: str, suffix: str) -> str:
    text = raw.lstrip("\ufeff")
    if suffix not in (".md", ".txt"):
        return text.strip()

    text = _YAML_FRONTMATTER_RE.sub("", text, count=1)
    lines = text.splitlines()
    for idx, line in enumerate(lines[:10]):
        if line.strip() == "---" and any(
            _EMAIL_HEADER_KEY_RE.match(prev.strip()) for prev in lines[:idx]
        ):
            text = "\n".join(lines[idx + 1 :])
            break
    return text.strip()


def classify_register(text: str, *, source_name: str = "") -> str:
    """Classify a prose document as email, sms, notes, or general using source medium and text cues."""
    low = source_name.lower()
    if low.endswith((".eml", ".mbox")):
        return "email"
    if low.endswith(".json"):
        return "sms"
    if low.endswith((".html", ".htm")) or "flomo" in low:
        return "notes"
    if _EMAIL_GREETING_RE.search(text):
        return "email"
    cue_hits = len(_NOTES_CUE_RE.findall(text))
    nws = len(re.sub(r"\s+", "", text))
    if cue_hits >= 2 or (cue_hits >= 1 and nws < 220):
        return "notes"
    return "general"


def load_corpus_documents(source: Path, *, author_filter: str = "") -> list[dict]:
    """Load and deduplicate documents from a file or directory."""
    if not source.exists():
        raise FileNotFoundError(f"Corpus source not found: {source}")

    files: list[Path] = []
    if source.is_file():
        files = [source]
    else:
        for candidate in sorted(source.rglob("*")):
            if not candidate.is_file():
                continue
            rel_parts = candidate.relative_to(source).parts
            if any(part.startswith(".") or part in _SKIP_DIRS for part in rel_parts):
                continue
            if candidate.suffix.lower() in _SUPPORTED_SUFFIXES:
                files.append(candidate)

    seen_hashes: set[str] = set()
    docs: list[dict] = []
    for path in files:
        suffix = path.suffix.lower()
        rel = path.name if source.is_file() else str(path.relative_to(source))
        for raw_doc in parse_corpus_file(path, author_filter=author_filter):
            cleaned = _strip_doc_metadata(raw_doc, suffix)
            if not cleaned:
                continue
            norm = re.sub(r"\s+", " ", cleaned).strip()
            digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)
            reg = classify_register(cleaned, source_name=rel)
            medium = infer_input_medium(rel, reg)
            mprof = INPUT_MEDIUM_PROFILES[medium]
            docs.append(
                {
                    "source": rel,
                    "text": cleaned,
                    "register": reg,
                    "medium": medium,
                    "tier": int(mprof["tier"]),
                    "trust_weight": float(mprof["trust_weight"]),
                }
            )
    return docs


def _char_bigrams(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", text)
    if len(compact) < 2:
        return {compact} if compact else set()
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def _extract_candidates(
    docs: list[dict],
    *,
    min_chars: int,
    max_chars: int,
    allowed_tiers: tuple[int, ...] | None = None,
    strict_outbound: bool = False,
) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for doc in docs:
        medium = doc.get("medium") or infer_input_medium(doc.get("source", ""), doc.get("register", "general"))
        mprof = INPUT_MEDIUM_PROFILES.get(medium, INPUT_MEDIUM_PROFILES["deliberate_prose"])
        tier = int(doc.get("tier", mprof["tier"]))
        trust_weight = float(doc.get("trust_weight", mprof["trust_weight"]))
        if allowed_tiers is not None and tier not in allowed_tiers:
            continue

        pieces: list[str] = []
        raw_doc = doc["text"]
        doc_nws = len(re.sub(r"\s+", "", raw_doc))
        if min_chars <= doc_nws <= max_chars and "|---" not in raw_doc:
            pieces.append(raw_doc.strip())
        for para in re.split(r"\n\s*\n", raw_doc):
            p = para.strip()
            if p:
                pieces.append(p)

        for piece in pieces:
            stripped = piece.strip()
            if stripped.startswith(("#", "|", ">", "```")) or "|---" in stripped:
                continue
            nws = len(re.sub(r"\s+", "", stripped))
            if not (min_chars <= nws <= max_chars):
                continue
            if _PII_RE.search(stripped):
                continue
            if (strict_outbound or medium == "informal_notes") and _PRIVATE_FINANCE_RE.search(stripped):
                continue
            if strict_outbound:
                if _AI_FORMAL_EXEMPLAR_RE.search(stripped):
                    continue
                if detect_unanchored_claims(stripped):
                    continue
            key = hashlib.sha256(re.sub(r"\s+", " ", stripped).encode("utf-8")).hexdigest()[:16]
            if key in seen:
                continue
            seen.add(key)

            lint_res = lint_text(stripped, register=doc["register"])
            if lint_res["defects"]:
                continue
            sug_ids = {s["rule_id"] for s in lint_res["suggestions"]}
            if sug_ids & _SEVERE_TRACK_B:
                continue

            prof = lint_res["profile"]
            asr = detect_asr_spoken_noise(stripped)
            eff_weight = trust_weight * (0.55 if asr["voice_asr_detected"] else 1.0)
            out.append(
                {
                    "text": stripped,
                    "source": doc["source"],
                    "register": doc["register"],
                    "medium": medium,
                    "tier": tier,
                    "trust_weight": round(eff_weight, 3),
                    "asr_noisy": asr["voice_asr_detected"],
                    "asr_hits": asr["filler_hits"],
                    "clause_med": prof["clause_len_median"],
                    "sug_count": len(lint_res["suggestions"]),
                    "compact": re.sub(r"\s+", "", stripped),
                    "bigrams": _char_bigrams(stripped),
                }
            )
    return out


def _is_overlapping_exemplar(cand: dict, chosen: dict) -> bool:
    ac = cand["compact"]
    bc = chosen["compact"]
    if ac in bc or bc in ac:
        return True
    return _jaccard(cand["bigrams"], chosen["bigrams"]) >= 0.55


def select_exemplars(
    docs: list[dict],
    profile: dict,
    *,
    max_shots: int = 4,
    target_register: str = "general",
) -> list[dict]:
    """Pick clean, diverse, non-overlapping voice-representative prose exemplars using MMR."""
    if max_shots <= 0 or not docs:
        return []

    scene_spec = get_output_scene_spec(target_register)
    allowed_tiers = tuple(scene_spec["allowed_exemplar_tiers"])
    strict_outbound = target_register in ("email", "outreach", "resume")

    candidates = _extract_candidates(
        docs,
        min_chars=50,
        max_chars=280,
        allowed_tiers=allowed_tiers,
        strict_outbound=strict_outbound,
    )
    if len(candidates) < max_shots:
        extra = _extract_candidates(
            docs,
            min_chars=30,
            max_chars=360,
            allowed_tiers=allowed_tiers,
            strict_outbound=strict_outbound,
        )
        seen_txt = {c["text"] for c in candidates}
        candidates.extend(c for c in extra if c["text"] not in seen_txt)

    if not candidates:
        return []

    target_clause = float(profile.get("clause_len_median") or 12.0)
    scored: list[dict] = []
    for cand in candidates:
        t = cand["text"]
        reg_bonus = 2.0 if cand["register"] == target_register else (0.8 if cand["register"] == "general" else 0.0)
        cadence_score = max(0.0, 2.0 - abs(cand["clause_med"] - target_clause) / 6.0)
        spec_bonus = (
            (1.0 if re.search(r"\d", t) else 0.0)
            + (0.6 if re.search(r"[A-Za-z]{2,}", t) else 0.0)
            + (0.6 if ("。" in t or ". " in t or t.endswith(".")) else 0.0)
        )
        clean_bonus = 1.5 if cand["sug_count"] == 0 else -0.5 * cand["sug_count"]
        asr_penalty = 0.4 * int(cand.get("asr_hits", 0))
        base_score = reg_bonus + cadence_score + spec_bonus + clean_bonus - asr_penalty
        raw_score = base_score * cand["trust_weight"] if base_score > 0 else base_score
        scored.append({**cand, "raw_score": raw_score})

    lo = min(c["raw_score"] for c in scored)
    hi = max(c["raw_score"] for c in scored)
    span = hi - lo
    for c in scored:
        c["norm_score"] = (c["raw_score"] - lo) / span if span > 0 else 1.0

    selected_cands: list[dict] = []
    pool = list(scored)
    while pool and len(selected_cands) < max_shots:
        eligible = [
            cand
            for cand in pool
            if not any(_is_overlapping_exemplar(cand, prev) for prev in selected_cands)
        ]
        if not eligible:
            break
        selected_sources = {c["source"] for c in selected_cands}
        has_fresh_source = any(c["source"] not in selected_sources for c in eligible)
        best_cand = None
        best_mmr = -1e9
        for cand in eligible:
            max_sim = max(
                (_jaccard(cand["bigrams"], prev["bigrams"]) for prev in selected_cands),
                default=0.0,
            )
            source_penalty = 0.25 if (has_fresh_source and cand["source"] in selected_sources) else 0.0
            mmr = 0.65 * cand["norm_score"] - 0.35 * max_sim - source_penalty
            if mmr > best_mmr:
                best_mmr = mmr
                best_cand = cand
        if best_cand is None:
            break
        selected_cands.append(best_cand)
        eligible.remove(best_cand)
        pool = eligible

    return [
        {
            "text": chosen["text"],
            "source": chosen["source"],
            "register": chosen["register"],
            "medium": chosen["medium"],
            "tier": chosen["tier"],
            "trust_weight": chosen["trust_weight"],
            "score": round(chosen["raw_score"], 2),
        }
        for chosen in selected_cands
    ]


def derive_l1_limits(profile: dict, register: str) -> dict[str, float]:
    """Calibrate per-register L1 punctuation limits gently toward observed prose habits."""
    if register not in REGISTER_L1_LIMITS:
        raise ValueError(f"Unknown register {register!r}; expected one of {tuple(REGISTER_L1_LIMITS)}")
    limits = dict(REGISTER_L1_LIMITS[register])
    pmap = profile.get("punctuation_per_1k") or {}

    if pmap.get("、", 0.0) > limits["、"]:
        limits["、"] = min(9.0, round(max(limits["、"], pmap["、"] * 1.25), 1))

    paren_rate = (float(pmap.get("（", 0.0)) + float(pmap.get("）", 0.0))) / 2.0
    if paren_rate > limits["（）"]:
        limits["（）"] = min(6.0, round(max(limits["（）"], paren_rate * 1.25), 1))

    return limits


def _format_toml(
    *,
    author_label: str,
    register: str,
    generated_at: str,
    profile: dict,
    l1_limits: dict[str, float],
    reg_counts: dict[str, int],
) -> str:
    lines = [
        "# Replica configuration generated by `replica init`",
        "",
        "[meta]",
        f"author = {json.dumps(author_label or 'default', ensure_ascii=False)}",
        f"register = {json.dumps(register, ensure_ascii=False)}",
        f"generated_at = {json.dumps(generated_at, ensure_ascii=False)}",
        f"doc_count = {int(profile['doc_count'])}",
        f"notes_docs = {int(reg_counts.get('notes', 0))}",
        f"email_docs = {int(reg_counts.get('email', 0))}",
        f"general_docs = {int(reg_counts.get('general', 0))}",
        f"sms_docs = {int(reg_counts.get('sms', 0))}",
        "",
        "[profile]",
        f"sentence_len_median = {profile['sentence_len_median']}",
        f"clause_len_median = {profile['clause_len_median']}",
        f"burstiness_b = {profile['burstiness_b']}",
        f"ascii_letter_pct = {profile['ascii_letter_pct']}",
        "",
        "[l1_limits]",
    ]
    for mark in ("、", "；", "——", "（）"):
        lines.append(f"{json.dumps(mark, ensure_ascii=False)} = {l1_limits[mark]}")
    lines.extend(
        [
            "",
            "[linter]",
            "extra_banned = []",
            "disabled_rules = []",
            "",
        ]
    )
    return "\n".join(lines)


def _format_voice_card(
    *,
    author_label: str,
    register: str,
    profile: dict,
    l1_limits: dict[str, float],
    reg_counts: dict[str, int],
    skew_warning: bool,
    exemplars: list[dict],
) -> str:
    pmap = profile["punctuation_per_1k"]
    title = f"# Voice Card ({author_label})" if author_label else "# Voice Card"
    lines = [
        title,
        "",
        f"> Register: `{register}` | Corpus: `{profile['doc_count']}` docs (`{profile['non_ws_chars']}` non-ws chars) | Measured split: notes `{reg_counts.get('notes', 0)}`, email `{reg_counts.get('email', 0)}`, general `{reg_counts.get('general', 0)}`",
        "",
    ]
    if skew_warning:
        lines.extend(
            [
                "> **Register-Skew Notice**: >80% of indexed documents are informal notes while target register is `email`. Do not copy diary markers into outreach drafts; pair Stage-1 generation with external examples or `observe` pairs.",
                "",
            ]
        )
    lines.extend(
        [
            "## 1. Stage-1 Generative Floor (`80% ASD-STE100` + Layer-0 Anti-Calque + `nofluff`)",
            "",
            "- **80% ASD-STE100 Structure**: Short clauses (`<=20` EN words / `<=25` ZH chars), active voice (`who + concrete verb + object`), 1 point per clause, condition before action; keep domain terms and honest epistemic/statistical bounds intact.",
            "- **Layer-0 Zero Grammar Defects & Calques**: Close `针对…` / `排查出…` clauses with `…的问题`; forbid invalid subject-verb pairs (`提案试运行`) and machine-translated calques (`API 契约`, `差异评论`, `交卷契约`, `证据底稿`, `确认卡点`).",
            "- **Deletion & Follow-up Tests**: Drop any adjective, clause, or transition that removes zero facts; every technical claim must name the concrete failure and deterministic mechanism.",
            "- **No fake antitheses or label colons**: Drop unprompted `不是…而是…` / `It's not just X — it's Y` reversals and `短标签：正文` lines.",
            "- **Unpack compressed sentences**: Split single-sentence `先…再…看…` chains and `>15`-char pre-modifiers into short declarative clauses.",
            "",
            "## 2. Measured L1 Cadence & Guardrail Targets",
            "",
            f"- **Sentence / Clause median**: `{profile['sentence_len_median']}` / `{profile['clause_len_median']}` chars | **ASCII code-switching**: `{profile['ascii_letter_pct']}%`",
            f"- **Comma (`，`) / Period (`。`) baseline**: `{pmap['，']}/1k` / `{pmap['。']}/1k`",
            f"- **Linter caps (`{register}`)**: `、` <= `{l1_limits['、']}/1k`, `；` <= `{l1_limits['；']}/1k`, `——` <= `{l1_limits['——']}/1k`, `（）` <= `{l1_limits['（）']}/1k`",
            "",
        ]
    )
    l2 = profile.get("discourse_l2") or {}
    l3 = profile.get("stance_l3") or {}
    if l2 or l3:
        sig_conns = ", ".join(f"`{c['term']}` ({c['per_1k']}/1k)" for c in (l3.get("signature_connectors") or [])) or "none observed yet"
        cal_ratio = l3.get("calibration_ratio")
        cal_str = f"`{cal_ratio:.0%}` calibrated vs hype" if isinstance(cal_ratio, (int, float)) else "neutral / unmeasured"
        lines.extend(
            [
                "## 2.5 Measured L2 Discourse Structure & L3 Epistemic Fingerprint",
                "",
                f"- **Paragraph rhythm**: `{l2.get('paragraphs_per_doc_median', 0.0)}` paras/doc · `{l2.get('sentences_per_paragraph_median', 0.0)}` sents/para | **Question rate**: `{l2.get('question_sentence_pct', 0.0)}%`",
                f"- **Opening / Closing bias**: `{l2.get('dominant_opening', 'direct_statement')}` -> `{l2.get('dominant_closing', 'abrupt_statement')}`",
                f"- **Epistemic stance (`L3`)**: {cal_str} (calibrated `{l3.get('calibrated_hedges_per_1k', 0.0)}/1k` vs absolutist `{l3.get('absolutist_hype_per_1k', 0.0)}/1k`)",
                f"- **Signature natural connectors (closed-class delta)**: {sig_conns}",
                "",
            ]
        )
    lines.extend(
        [
            "## 3. Selected Positive Exemplars",
            "",
        ]
    )
    if exemplars:
        for idx, ex in enumerate(exemplars, 1):
            tier = ex.get("tier", 2)
            medium = ex.get("medium", "deliberate_prose")
            lines.append(f"### E{idx} (`{ex['register']}` · Tier {tier} `{medium}` · `{ex['source']}`)")
            for qline in ex["text"].splitlines():
                lines.append(f"> {qline}")
            lines.append("")
    else:
        lines.append("_No clean exemplars passed medium-tier and quality filtering; add curated human excerpts manually._")
        lines.append("")
    return "\n".join(lines)


def _scaffold_bundle_files(out_dir: Path, author_label: str) -> list[str]:
    """Create starter .replica/ identity, privacy, and memory files idempotently."""
    label = author_label or "Personal"
    mem_dir = out_dir / "memory"
    mem_dir.mkdir(parents=True, exist_ok=True)

    templates: dict[Path, str] = {
        out_dir / "identity.md": (
            f"# Identity Kernel ({label})\n\n"
            "<!-- visibility: public -->\n"
            "## Public Anchor\n"
            "- Role: Describe your primary role, craft, or public focus in 1-2 factual lines.\n"
            "- Technical / Domain Focus: Core stack, domain expertise, and verified public links.\n\n"
            "<!-- visibility: work -->\n"
            "## Working Boundaries\n"
            "- Default stance: State concrete mechanisms and direct asks before background.\n"
            "- Outbound rule: Never invent metrics, commit to unverified deadlines, or copy internal aliases.\n\n"
            "<!-- visibility: private -->\n"
            "## Private Notes (Never Exported to Outbound Scenes)\n"
            "- Personal reflections, unverified hypotheses, or salary/contract notes belong here.\n"
        ),
        out_dir / "privacy.toml": (
            "# Outbound Privacy Gate configuration for `replica lint --privacy`\n\n"
            "[outbound]\n"
            "allow_private_sections = false\n"
            "# Add internal codenames, client identifiers, or secret tokens to block in outbound text:\n"
            "blocked_terms = []\n"
            "# Add regex patterns (e.g. 'INTERNAL-[0-9]+', '[A-Za-z0-9._%+-]+@internal\\\\.local'):\n"
            "blocked_patterns = []\n"
        ),
        mem_dir / "projects.md": (
            "# Projects Memory\n\n"
            "<!-- visibility: work -->\n"
            "## Example Project\n"
            "- **Problem**: Concrete failure mode or user friction this project solved.\n"
            "- **Mechanism**: Deterministic change, architecture, or workflow you built.\n"
            "- **Verified Metrics**: Exact before/after counts, latency, or benchmark results.\n\n"
            "<!-- visibility: private -->\n"
            "## Internal / Unreleased Notes\n"
            "- Keep unreleased experiments or NDA-sensitive drafts in this private section.\n"
        ),
        mem_dir / "people.md": (
            "# People & Recipient Profiles\n\n"
            "<!-- visibility: work -->\n"
            "## Example Peer\n"
            "- **Intimacy**: peer\n"
            "- **Form of address**: First name or direct casual greeting\n"
            "- **Shared context**: Collaborated on docs/CLI debugging; keep replies under 3 short lines.\n"
        ),
    }

    bundle_paths: list[str] = []
    for path, content in templates.items():
        if not path.exists():
            path.write_text(content, encoding="utf-8")
        bundle_paths.append(str(path))
    return bundle_paths


def split_sealed_holdout(
    docs: list[dict],
    *,
    holdout_ratio: float = 0.2,
    min_docs: int = 5,
) -> tuple[list[dict], list[dict]]:
    """Deterministically partition ~20% of docs into a sealed holdout set before voice compilation."""
    if len(docs) < min_docs or holdout_ratio <= 0:
        return list(docs), []
    holdout_n = max(1, int(round(len(docs) * holdout_ratio)))
    if len(docs) - holdout_n < 3:
        holdout_n = max(0, len(docs) - 3)
    if holdout_n <= 0:
        return list(docs), []

    keyed = sorted(
        docs,
        key=lambda d: hashlib.sha256(
            f"{d.get('source', '')}\n{d.get('text', '')}".encode("utf-8")
        ).hexdigest(),
    )
    holdout = keyed[:holdout_n]
    train = keyed[holdout_n:]
    return train, holdout


def render_distill_prompt(bundle_dir: Path) -> str:
    """Render a Delta-Only L3 Cognitive & Stance distillation prompt for the host coding agent."""
    card_path = bundle_dir / "voice-card.md"
    lex_path = bundle_dir / "lexicon.json"
    holdout_path = bundle_dir / "holdout.json"
    card_txt = card_path.read_text(encoding="utf-8") if card_path.is_file() else ""
    lex_summary = ""
    if lex_path.is_file():
        lex = json.loads(lex_path.read_text(encoding="utf-8"))
        zero_preview = ", ".join(lex.get("zero_hit_terms", [])[:15])
        lex_summary = (
            f"Lexicon active={lex.get('active')} ({lex.get('corpus_non_ws_chars', 0)} chars); "
            f"zero-hit sample: {zero_preview}"
        )
    holdout_note = ""
    if holdout_path.is_file():
        hd = json.loads(holdout_path.read_text(encoding="utf-8"))
        holdout_note = (
            f"Sealed holdout active={hd.get('active')} "
            f"(train={hd.get('train_doc_count')} docs, sealed_holdout={hd.get('holdout_doc_count')} docs — DO NOT inspect holdout files)."
        )

    lines = [
        "# Replica L3 Cognitive & Stance Distillation Prompt (Delta-Only)",
        "",
        "You are distilling **L3 cognitive, decision, and rhetorical stance rules** from the training-only voice card below.",
        "Apply the strict **Delta Criterion**:",
        "1. For every candidate rule, ask: *'Would a bare LLM already write this way without this author's corpus?'* If YES, DELETE IT.",
        "2. Ban vague personality adjectives ('concise', 'professional', 'authentic'). Every rule MUST follow: `When situation X occurs -> this author does Y (evidence: E#)`.",
        "3. Capture ONLY transferable decision/rhetorical patterns (opening move, evidence threshold, tradeoff honesty, what this author deliberately omits, closing move) — NEVER copy topic-specific nouns.",
        "4. Output 4 to 6 crisp bullet rules under `## 4. L3 Cognitive & Decision Delta` ready to append to `.replica/voice-card.md`.",
        "",
    ]
    if holdout_note:
        lines.append(f"> {holdout_note}")
    if lex_summary:
        lines.append(f"> {lex_summary}")
    lines.extend(["", "## Training Voice Card (L1 + L2 + L3 Measurements & Exemplars)", "", card_txt.strip()])
    return "\n".join(lines)


def audit_corpus_hygiene(docs: list[dict]) -> dict:
    """Inspect corpus documents for AI-draft contamination, Layer-0 grammar/calque defects, and ASR noise."""
    clean_docs = 0
    layer0_flagged_docs = 0
    slop_contaminated_docs = 0
    asr_noisy_docs = 0
    quarantined_from_lexicon = 0
    for d in docs:
        txt = d.get("text", "")
        if not txt:
            continue
        reg = d.get("register", "general")
        l_res = lint_text(txt, register=reg if reg in REGISTER_L1_LIMITS else "general")
        sug_ids = {s["rule_id"] for s in l_res["suggestions"]}
        has_l0 = bool(sug_ids & LAYER0_RULE_IDS)
        severe_hits = len(sug_ids & _SEVERE_TRACK_B)
        buzz_hits = sum(1 for bw in DEFAULT_BUZZWORDS if bw in txt)
        is_ai_polluted = bool(l_res["defects"]) or (severe_hits >= 2 and buzz_hits >= 2) or buzz_hits >= 3
        asr = detect_asr_spoken_noise(txt)
        if has_l0:
            layer0_flagged_docs += 1
        if is_ai_polluted:
            slop_contaminated_docs += 1
            quarantined_from_lexicon += 1
        if asr["voice_asr_detected"]:
            asr_noisy_docs += 1
        if not has_l0 and not is_ai_polluted:
            clean_docs += 1
    total = len(docs)
    return {
        "total_docs": total,
        "clean_docs": clean_docs,
        "clean_ratio": round(clean_docs / max(1, total), 3),
        "layer0_flagged_docs": layer0_flagged_docs,
        "slop_contaminated_docs": slop_contaminated_docs,
        "asr_noisy_docs": asr_noisy_docs,
        "quarantined_from_lexicon": quarantined_from_lexicon,
    }


def _is_ai_polluted_corpus_doc(doc: dict) -> bool:
    """Detect pasted raw AI drafts inside a personal folder so they do not poison zero-hit lexicon masks."""
    txt = doc.get("text", "")
    if not txt:
        return True
    buzz_hits = sum(1 for bw in DEFAULT_BUZZWORDS if bw in txt)
    if buzz_hits >= 3:
        return True
    reg = doc.get("register", "general")
    l_res = lint_text(txt, register=reg if reg in REGISTER_L1_LIMITS else "general")
    if any(f["rule_id"] in ("chatbot-wrapper", "chatbot-citation-leak") for f in l_res["defects"]):
        return True
    sug_ids = {s["rule_id"] for s in l_res["suggestions"]}
    return len(sug_ids & _SEVERE_TRACK_B) >= 2 and buzz_hits >= 2


def compile_personal_lexicon(
    docs: list[dict],
    *,
    candidate_terms: tuple[str, ...] = DEFAULT_MANNERED_JARGON,
    min_corpus_chars: int = 5000,
) -> dict:
    """Compile a privacy-safe personal lexicon index (aggregate counts only, zero raw text).

    Quarantines pasted chatbot/AI-slop drafts (`_is_ai_polluted_corpus_doc`) unless all docs would be
    filtered, preventing stray unedited AI outputs from erasing zero-hit discriminators.
    """
    medium_ok = [
        d
        for d in docs
        if d.get("text")
        and INPUT_MEDIUM_PROFILES.get(d.get("medium", "deliberate_prose"), {}).get("allow_lexicon", True)
    ]
    decontaminated = [d for d in medium_ok if not _is_ai_polluted_corpus_doc(d)]
    eligible_docs = decontaminated if decontaminated else medium_ok
    quarantined_count = max(0, len(medium_ok) - len(eligible_docs))
    joined = "\n".join(d["text"] for d in eligible_docs)
    non_ws_chars = len(re.sub(r"\s+", "", joined))
    counts = {term: joined.count(term) for term in candidate_terms}
    zero_hit = [term for term, cnt in counts.items() if cnt == 0]
    active = non_ws_chars >= min_corpus_chars
    return {
        "schema_version": 2,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "corpus_docs": len(eligible_docs),
        "quarantined_ai_docs": quarantined_count,
        "corpus_non_ws_chars": non_ws_chars,
        "min_corpus_chars": min_corpus_chars,
        "active": active,
        "zero_hit_terms": zero_hit,
        "term_counts": counts,
    }


def compile_voice_kit(
    source: Path,
    out_dir: Path,
    *,
    register: str = "general",
    max_shots: int = 4,
    author_label: str = "",
    author_filter: str = "",
    bundle: bool = False,
    min_lexicon_chars: int = 5000,
    holdout_ratio: float = 0.2,
) -> dict:
    """Compile a personal corpus directory or file into replica.toml, voice-card.md, lexicon.json, and holdout.json."""
    if register not in REGISTER_L1_LIMITS:
        raise ValueError(f"Unknown register {register!r}; expected one of {tuple(REGISTER_L1_LIMITS)}")

    all_docs = load_corpus_documents(source, author_filter=author_filter)
    if not all_docs:
        raise ValueError(f"No readable prose documents found under: {source}")

    docs, holdout_docs = split_sealed_holdout(all_docs, holdout_ratio=holdout_ratio)

    all_reg_counts = {"notes": 0, "email": 0, "general": 0, "sms": 0}
    all_medium_counts: dict[str, int] = {}
    for d in all_docs:
        all_reg_counts[d["register"]] = all_reg_counts.get(d["register"], 0) + 1
        med = d.get("medium", "deliberate_prose")
        all_medium_counts[med] = all_medium_counts.get(med, 0) + 1

    reg_counts = {"notes": 0, "email": 0, "general": 0, "sms": 0}
    medium_counts: dict[str, int] = {}
    for d in docs:
        reg_counts[d["register"]] = reg_counts.get(d["register"], 0) + 1
        med = d.get("medium", "deliberate_prose")
        medium_counts[med] = medium_counts.get(med, 0) + 1

    informal_share = all_medium_counts.get("informal_notes", 0) / len(all_docs)
    email_share = all_reg_counts.get("email", 0) / len(all_docs)
    skew_warning = (
        register == "email"
        and len(all_docs) >= 3
        and (
            (all_reg_counts["notes"] / len(all_docs)) > 0.80
            or informal_share > 0.80
            or (len(all_docs) >= 10 and email_share < 0.15)
        )
    )

    preferred_docs = [d for d in docs if d["register"] == register]
    if len(preferred_docs) >= 2:
        profile_source = [d["text"] for d in preferred_docs]
    else:
        cadence_eligible = [
            d["text"]
            for d in docs
            if INPUT_MEDIUM_PROFILES.get(d.get("medium", "deliberate_prose"), {}).get("allow_l1_cadence", True)
        ]
        profile_source = cadence_eligible if len(cadence_eligible) >= 2 else [d["text"] for d in docs]
    profile = profile_texts(profile_source)
    l1_limits = derive_l1_limits(profile, register)
    exemplars = select_exemplars(
        docs,
        profile,
        max_shots=max_shots,
        target_register=register,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

    toml_path = out_dir / "replica.toml"
    card_path = out_dir / "voice-card.md"

    toml_path.write_text(
        _format_toml(
            author_label=author_label,
            register=register,
            generated_at=generated_at,
            profile=profile,
            l1_limits=l1_limits,
            reg_counts=reg_counts,
        ),
        encoding="utf-8",
    )
    card_path.write_text(
        _format_voice_card(
            author_label=author_label,
            register=register,
            profile=profile,
            l1_limits=l1_limits,
            reg_counts=reg_counts,
            skew_warning=skew_warning,
            exemplars=exemplars,
        ),
        encoding="utf-8",
    )

    bundle_files = _scaffold_bundle_files(out_dir, author_label) if bundle else []
    hygiene = audit_corpus_hygiene(docs)
    lexicon = compile_personal_lexicon(docs, min_corpus_chars=min_lexicon_chars)
    lexicon_path = out_dir / "lexicon.json"
    lexicon_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    holdout_profile = profile_texts([d["text"] for d in holdout_docs]) if holdout_docs else None
    train_all_profile = profile_texts([d["text"] for d in docs]) if docs else None
    holdout_payload = {
        "schema_version": 2,
        "generated_at": generated_at,
        "active": bool(holdout_docs),
        "holdout_ratio": holdout_ratio,
        "total_doc_count": len(all_docs),
        "train_doc_count": len(docs),
        "holdout_doc_count": len(holdout_docs),
        "medium_counts": medium_counts,
        "corpus_hygiene": hygiene,
        "holdout_doc_hashes": [
            hashlib.sha256(d["text"].encode("utf-8")).hexdigest()[:16] for d in holdout_docs
        ],
        "train_profile": train_all_profile,
        "holdout_profile": holdout_profile,
    }
    holdout_path = out_dir / "holdout.json"
    holdout_path.write_text(json.dumps(holdout_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "config_path": str(toml_path),
        "voice_card_path": str(card_path),
        "lexicon_path": str(lexicon_path),
        "holdout_path": str(holdout_path),
        "holdout_active": bool(holdout_docs),
        "holdout_doc_count": len(holdout_docs),
        "lexicon_active": lexicon["active"],
        "lexicon_zero_hit_count": len(lexicon["zero_hit_terms"]),
        "corpus_hygiene": hygiene,
        "doc_count": len(docs),
        "total_doc_count": len(all_docs),
        "register": register,
        "register_counts": reg_counts,
        "medium_counts": medium_counts,
        "skew_warning": skew_warning,
        "selected_exemplars": len(exemplars),
        "l1_limits": l1_limits,
        "discourse_l2": profile["discourse_l2"],
        "stance_l3": profile["stance_l3"],
        "bundle_files": bundle_files,
    }


def ingest_gold_exemplar(
    bundle_dir: Path,
    text: str,
    *,
    scene: str = "outreach",
    label: str = "",
    tier: int | None = None,
    force: bool = False,
) -> dict:
    """Incrementally promote a single human-approved gold sample into voice-card.md & lexicon.json.

    Enforces both the outbound privacy gate and a fail-closed Corpus Anti-Self-Poisoning Quality Gate
    (blocking Track-A defects, Layer-0 grammar/calque defects, and severe AI-slop clusters unless `force=True`).
    """
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    cleaned = _strip_doc_metadata(text, ".md").strip()
    if len(re.sub(r"\s+", "", cleaned)) < 12:
        raise ValueError("Ingested text is too short (need at least 12 non-whitespace chars).")

    priv_path = bundle_dir / "privacy.toml"
    if priv_path.is_file():
        priv = load_privacy_config(priv_path)
        priv_hits = check_privacy(
            cleaned,
            blocked_terms=priv["blocked_terms"],
            blocked_patterns=priv["blocked_patterns"],
        )
        if priv_hits:
            return {
                "ok": False,
                "privacy_blocked": True,
                "quality_blocked": False,
                "duplicate": False,
                "exemplar_id": None,
                "scene": scene,
                "message": "Refused to ingest sample containing restricted privacy.toml terms/patterns.",
            }

    scene_spec = get_output_scene_spec(scene)
    register = str(scene_spec["register"])
    if not force:
        lint_res = lint_text(cleaned, register=register if register in REGISTER_L1_LIMITS else "general")
        blocking_defects = [f["rule_id"] for f in lint_res["defects"]]
        layer0_issues = [x["rule_id"] for x in detect_layer0_issues(cleaned)]
        severe_slop = sorted({s["rule_id"] for s in lint_res["suggestions"]} & _SEVERE_TRACK_B)
        quality_issues = sorted(set(blocking_defects + layer0_issues + severe_slop))
        if quality_issues:
            return {
                "ok": False,
                "privacy_blocked": False,
                "quality_blocked": True,
                "quality_issues": quality_issues,
                "duplicate": False,
                "exemplar_id": None,
                "scene": scene,
                "message": (
                    f"Refused to ingest sample failing Layer-0 / anti-slop corpus gate ({', '.join(quality_issues)}). "
                    "Fix the defect or pass --force if intentional."
                ),
            }
    if tier is None:
        eff_tier = 1 if scene in ("email", "outreach", "resume") else (3 if scene in ("sms", "notes") else 2)
    else:
        eff_tier = int(tier)
    medium = (
        "curated_outbound"
        if eff_tier == 1
        else ("deliberate_prose" if eff_tier == 2 else ("informal_chat" if scene == "sms" else "informal_notes"))
    )

    card_path = bundle_dir / "voice-card.md"
    card_txt = card_path.read_text(encoding="utf-8") if card_path.is_file() else "# Voice Card\n\n## 3. Selected Positive Exemplars\n\n"

    # Deduplicate against existing quoted exemplar text
    norm_new = re.sub(r"\s+", "", cleaned)
    existing_blocks = re.findall(r"(?m)^### E(\d+)[^\n]*\n((?:>[^\n]*\n?)+)", card_txt)
    existing_ids = [int(m[0]) for m in existing_blocks]
    for eid, body_raw in existing_blocks:
        body_plain = "\n".join(re.sub(r"^>\s?", "", ln) for ln in body_raw.splitlines())
        if re.sub(r"\s+", "", body_plain) == norm_new:
            return {
                "ok": True,
                "privacy_blocked": False,
                "duplicate": True,
                "exemplar_id": f"E{eid}",
                "scene": scene,
                "register": register,
                "tier": eff_tier,
                "voice_card_path": str(card_path),
            }

    next_id = f"E{max(existing_ids, default=0) + 1}"
    safe_label = (label.strip() or f"{scene}-gold").replace("`", "")
    header = f"### {next_id} (`{register}` · `{scene}` · Tier {eff_tier} `{medium}` · gold standard · `{safe_label}`)"
    quoted = "\n".join(f"> {ln}" if ln.strip() else ">" for ln in cleaned.splitlines())
    block = f"{header}\n{quoted}\n\n"

    m_sec4 = re.search(r"(?m)^##\s+4\.", card_txt)
    if m_sec4:
        updated_card = card_txt[: m_sec4.start()].rstrip() + "\n\n" + block + card_txt[m_sec4.start() :]
    else:
        if "## 3." not in card_txt:
            card_txt = card_txt.rstrip() + "\n\n## 3. Selected Positive Exemplars\n\n"
        updated_card = card_txt.rstrip() + "\n\n" + block
    card_path.write_text(updated_card, encoding="utf-8")

    # Incrementally update lexicon.json (aggregate counts only, zero raw text)
    lex_path = bundle_dir / "lexicon.json"
    if lex_path.is_file():
        lex = json.loads(lex_path.read_text(encoding="utf-8"))
        term_counts = dict(lex.get("term_counts") or {t: 0 for t in DEFAULT_MANNERED_JARGON})
        for t in DEFAULT_MANNERED_JARGON:
            term_counts.setdefault(t, 0)
            term_counts[t] = int(term_counts[t]) + cleaned.count(t)
        total_chars = int(lex.get("corpus_non_ws_chars", 0)) + len(norm_new)
        min_chars = int(lex.get("min_corpus_chars", 5000))
        lex["generated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        lex["corpus_docs"] = int(lex.get("corpus_docs", 0)) + 1
        lex["corpus_non_ws_chars"] = total_chars
        lex["active"] = total_chars >= min_chars
        lex["term_counts"] = term_counts
        lex["zero_hit_terms"] = [t for t, c in term_counts.items() if int(c) == 0]
        lex_path.write_text(json.dumps(lex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lex_chars = total_chars
    else:
        lex_chars = len(norm_new)

    return {
        "ok": True,
        "privacy_blocked": False,
        "quality_blocked": False,
        "duplicate": False,
        "exemplar_id": next_id,
        "scene": scene,
        "register": register,
        "tier": eff_tier,
        "medium": medium,
        "voice_card_path": str(card_path),
        "lexicon_chars": lex_chars,
    }

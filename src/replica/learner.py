"""Layer-4 Zero-friction diff learner extracting author habits from edits (stdlib-only)."""

from __future__ import annotations

import difflib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from .critique import add_critique
from .linter import DEFAULT_BUZZWORDS, detect_layer0_issues, lint_text
from .media import INPUT_MEDIUM_PROFILES, detect_asr_spoken_noise
from .stylometry import profile_texts

_DEFAULT_PAIR_STOPWORDS = frozenset({"我们", "一个", "这个", "那个", "可以", "就是", "进行", "通过"})
_SUBSTRING_CLEAN_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9_-]+")

# Runtime/harness pseudo-user wrappers injected by Claude Code, Codex, and OMP (NOT human speech)
_SYSTEM_USER_PREFIXES: tuple[str, ...] = (
    "<task-notification>",
    "<system-reminder>",
    "<command-message>",
    "<local-command-",
    "<user-prompt-submit-hook>",
    "<context_summary>",
    "base directory for this skill:",
    "this session is being continued from a previous conversation",
    "[request interrupted",
)

# Layer-1 high-precision unambiguous prose/tone/voice critique cues (safe to trigger standalone)
_SESSION_STRONG_VOICE_RE = re.compile(
    r"(?:AI\s*味|太\s*AI|AI\s*(?:特征|腔|感|表达)|机器味|太书面|太紧绷|太口语|偏口语|偏向口语化|口语化|"
    r"不像我|我的(?:语气|口吻|风格|语调)|模仿(?:学习)?我的(?:这个)?(?:风格|语气|口吻)|"
    r"语气(?:太|偏|上要|不对|怪|重)|口吻(?:太|偏|不对|怪)|说人话|改轻松|太客套|自嗨|套话|词藻|像人一点|"
    r"去\s*AI\s*味|(?:严肃|客观|专业).{0,8}语气|"
    r"语病|病句|机翻|翻译腔|直译|生造词|主谓搭配|缺宾语|不通顺|拗口|读不通|不像人话|"
    r"\b(?:sounds?\s+like\s+ai|too\s+(?:formal|stiff|robotic|salesy|chatty)|"
    r"sound\s+like\s+me|my\s+(?:tone|voice|style)|less\s+(?:formal|salesy|robotic|stiff)|"
    r"translationese|calque|ungrammatical|ai\s+slop)\b)",
    re.IGNORECASE,
)

# Layer-2 softer cues (require explicit prose/document anchor so tech choices like "不要用 LibreOffice" never fire)
_SESSION_SOFT_STRUCT_RE = re.compile(
    r"(?:太长了|太啰嗦|啰嗦|精简一下|太散了|别铺垫|直接说重点|去掉废话|"
    r"(?<!合并的)压缩(?:一下|成|到|篇幅|字数)|"
    r"\b(?:too\s+wordy|too\s+long|cut\s+the\s+fluff|more\s+concise)\b)",
    re.IGNORECASE,
)
_SESSION_SOFT_SUB_RE = re.compile(
    r"(?:别吹|不要吹|没落地|没上线|不要写这段|删掉这段|面试官看不懂|定不了级|无锚|外部锚|"
    r"\b(?:don't\s+hype|not\s+shipped|remove\s+this\s+claim)\b)",
    re.IGNORECASE,
)
_SESSION_PROSE_ANCHOR_RE = re.compile(
    r"(?:邮件|求职信|自荐信|简历|文档|交付文档|回复|文案|正文|草稿|措辞|词藻|表达|语气|口吻|风格|段落|开头|结尾|标题|标点|"
    r"\b(?:email|draft|resume|cv|reply|copy|prose|tone|wording|phrasing|sentence|paragraph|outreach|readme)\b)",
    re.IGNORECASE,
)
# Exclude pure UI/visual/archive false friends when no prose/writing cue is present
_SESSION_NON_PROSE_NOISE_RE = re.compile(
    r"(?:压缩包|压缩文件|ui\s*设计|防护开关|开关右边|按钮|svg|图标|图注|表注|配色|布局|前端样式)",
    re.IGNORECASE,
)

# Explicit rejected-term extraction: require quotes for English/mixed tokens and word boundaries; block CLI flags
_SESSION_REJECT_CLAUSE_RE = re.compile(
    r"(?:(?:别用|不要用|去掉|删掉|禁用|避免|禁写)\s*"
    r"([「『\"'“‘`][^」』\"'”’`\n]{2,20}[」』\"'”’`](?:\s*(?:和|与|及|或|、|,|，)\s*[「『\"'“‘`][^」』\"'”’`\n]{2,20}[」』\"'”’`])*)"
    r"|\b(?:don't\s+use|avoid|drop|replace|ban)\s+"
    r"([\"'“‘`][A-Za-z0-9\u4e00-\u9fff _-]{2,24}[\"'”’`](?:\s*(?:,|and|or)\s*[\"'“‘`][A-Za-z0-9\u4e00-\u9fff _-]{2,24}[\"'”’`])*))",
    re.IGNORECASE,
)
_QUOTED_INNER_TOKEN_RE = re.compile(
    r"(?:「([^」\n]{2,24})」|『([^』\n]{2,24})』|“([^”\n]{2,24})”|‘([^’\n]{2,24})’|\"([^\"\n]{2,24})\"|'([^'\n]{2,24})'|`([^`\n]{2,24})`)"
)
_SESSION_CJK_UNQUOTED_REJECT_RE = re.compile(
    r"(?:别用|不要用|去掉|删掉)(?:那个|这个)?([\u4e00-\u9fff]{2,5})(?:这个词|这种词|两字|两个字|四字|这几个字)"
)
_CLI_OR_TECH_REJECT_STOP = frozenset(
    {
        "libreoffice", "mmdb", "mrs", "docker", "python", "bash", "curl", "npm", "pip",
        "git", "redis", "sqlite", "chrome", "safari", "playwright", "yaml", "json", "pdf",
        "docx", "excel", "word", "patch", "svg", "html", "css",
    }
)
_LOCAL_PATH_SANITIZE_RE = re.compile(r"(?:/(?:Users|Volumes|home|private/tmp)/[^\s\"'，。；]+|[A-Za-z]:\\[^\s\"'，。；]+)")


def load_pairs_from_dir(pairs_dir: Path) -> list[dict]:
    """Load matched <stem>.draft.{md,txt} and <stem>.final.{md,txt} pairs from a folder."""
    if not pairs_dir.is_dir():
        raise FileNotFoundError(f"Pairs directory not found: {pairs_dir}")

    draft_map: dict[str, Path] = {}
    final_map: dict[str, Path] = {}
    for p in sorted(pairs_dir.iterdir()):
        if not p.is_file():
            continue
        name = p.name
        for ext in (".md", ".txt"):
            if name.endswith(f".draft{ext}"):
                stem = name[: -len(f".draft{ext}")]
                draft_map.setdefault(stem, p)
            elif name.endswith(f".final{ext}"):
                stem = name[: -len(f".final{ext}")]
                final_map.setdefault(stem, p)

    pairs: list[dict] = []
    for stem in sorted(draft_map):
        if stem not in final_map:
            continue
        pairs.append(
            {
                "id": stem,
                "before": draft_map[stem].read_text(encoding="utf-8"),
                "after": final_map[stem].read_text(encoding="utf-8"),
            }
        )
    return pairs


def load_pairs_from_ledger(ledger_path: Path) -> list[dict]:
    """Extract matched (original -> final) pairs from an observer JSONL ledger."""
    if not ledger_path.exists():
        raise FileNotFoundError(f"Ledger not found: {ledger_path}")

    originals: dict[str, dict] = {}
    finals: dict[str, dict] = {}
    for raw in ledger_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        rec = json.loads(raw)
        eid = rec.get("entry_id")
        if not eid:
            continue
        if rec.get("kind") == "original":
            originals[eid] = rec
        elif rec.get("kind") == "final":
            finals[eid] = rec

    pairs: list[dict] = []
    for eid, orig in originals.items():
        fin = finals.get(eid)
        if not fin:
            continue
        pairs.append(
            {
                "id": eid,
                "before": orig.get("text", ""),
                "after": fin.get("text", ""),
                "register": orig.get("register", ""),
                "bucket": fin.get("bucket", ""),
            }
        )
    return pairs


def load_pairs_from_git(
    repo_dir: Path,
    *,
    max_commits: int = 10,
    exts: tuple[str, ...] = (".md", ".txt"),
) -> list[dict]:
    """Extract modified prose file pairs from recent commits in a git repository."""
    if not repo_dir.is_dir():
        raise FileNotFoundError(f"Git repository directory not found: {repo_dir}")

    log_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "log", f"-n{max_commits}", "--name-only", "--diff-filter=M", "--format=__COMMIT__:%H"],
        capture_output=True,
        text=True,
        check=True,
    )

    pairs: list[dict] = []
    current_commit = ""
    for raw_line in log_proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("__COMMIT__:"):
            current_commit = line.split(":", 1)[1]
            continue
        if not current_commit or not line.endswith(exts):
            continue

        prev = subprocess.run(
            ["git", "-C", str(repo_dir), "show", f"{current_commit}^:{line}"],
            capture_output=True,
            text=True,
        )
        curr = subprocess.run(
            ["git", "-C", str(repo_dir), "show", f"{current_commit}:{line}"],
            capture_output=True,
            text=True,
        )
        if prev.returncode == 0 and curr.returncode == 0 and prev.stdout != curr.stdout:
            pairs.append(
                {
                    "id": f"{current_commit[:7]}:{line}",
                    "before": prev.stdout,
                    "after": curr.stdout,
                }
            )
    return pairs


def _extract_deleted_units(before: str, after: str) -> set[str]:
    """Identify deleted/replaced terms absent from the final revision of a pair."""
    found: set[str] = set()
    sm = difflib.SequenceMatcher(None, before, after)
    deleted_chunks: list[str] = []
    for tag, i1, i2, _j1, _j2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            chunk = before[i1:i2].strip()
            if chunk:
                deleted_chunks.append(chunk)

    combined_deleted = " ".join(deleted_chunks)

    # 1) Track known buzzwords / multi-char chunks deleted across edits
    for bw in DEFAULT_BUZZWORDS:
        if bw in combined_deleted and bw not in after:
            found.add(bw)

    # 2) Extract clean CJK phrases (2..8 chars) and ASCII tokens (3..24 chars) inside deleted chunks
    for chunk in deleted_chunks:
        cleaned = _SUBSTRING_CLEAN_RE.sub(" ", chunk).strip()
        for part in cleaned.split():
            if part in _DEFAULT_PAIR_STOPWORDS:
                continue
            if re.fullmatch(r"[A-Za-z0-9_-]{3,24}", part):
                if part not in after:
                    found.add(part)
            elif re.fullmatch(r"[\u4e00-\u9fff]{2,8}", part):
                if part not in after:
                    found.add(part)
            elif re.search(r"[\u4e00-\u9fff]", part):
                cjk_runs = re.findall(r"[\u4e00-\u9fff]{2,8}", part)
                for run in cjk_runs:
                    if run not in _DEFAULT_PAIR_STOPWORDS and run not in after:
                        found.add(run)
                        # Also extract common 2-char / 4-char prefixes like "值得注意" from "值得注意的是"
                        for n in (4, 5):
                            if len(run) > n:
                                sub = run[:n]
                                if sub not in after:
                                    found.add(sub)
                        if len(run) >= 4:
                            for idx in range(0, len(run) - 1):
                                bi = run[idx : idx + 2]
                                if bi not in _DEFAULT_PAIR_STOPWORDS and bi not in after:
                                    found.add(bi)
    return found


def analyze_edit_pairs(pairs: list[dict]) -> dict:
    """Summarize recurring deletions, length shifts, and punctuation changes across edit pairs."""
    if not pairs:
        return {
            "pair_count": 0,
            "avg_char_delta": 0.0,
            "avg_retention_ratio": 1.0,
            "clause_len_shift": 0.0,
            "punctuation_shifts": {},
            "frequent_deletions": [],
            "candidate_extra_banned": [],
            "suggested_toml_patch": "[linter]\nextra_banned = []\n",
        }

    del_counts: Counter[str] = Counter()
    char_deltas: list[int] = []
    retentions: list[float] = []
    punct_keys = ("、", "；", "——", "（）", "，", "。")
    punct_deltas: dict[str, list[float]] = {k: [] for k in punct_keys}
    clause_shifts: list[float] = []
    layer0_fixes = 0
    slop_rule_fixes = 0

    for pair in pairs:
        before = pair.get("before", "")
        after = pair.get("after", "")
        b_nws = len(re.sub(r"\s+", "", before))
        a_nws = len(re.sub(r"\s+", "", after))
        char_deltas.append(a_nws - b_nws)
        retentions.append(a_nws / max(1, b_nws))

        b_l0 = len(detect_layer0_issues(before))
        a_l0 = len(detect_layer0_issues(after))
        if b_l0 > a_l0:
            layer0_fixes += (b_l0 - a_l0)
        b_sug = len(lint_text(before)["suggestions"])
        a_sug = len(lint_text(after)["suggestions"])
        if b_sug > a_sug:
            slop_rule_fixes += (b_sug - a_sug)

        b_prof = profile_texts([before])
        a_prof = profile_texts([after])
        clause_shifts.append(a_prof["clause_len_median"] - b_prof["clause_len_median"])
        for k in punct_keys:
            b_rate = b_prof["punctuation_per_1k"].get(k if k != "（）" else "（", 0.0)
            a_rate = a_prof["punctuation_per_1k"].get(k if k != "（）" else "（", 0.0)
            if k == "（）":
                b_rate = (b_prof["punctuation_per_1k"]["（"] + b_prof["punctuation_per_1k"]["）"]) / 2.0
                a_rate = (a_prof["punctuation_per_1k"]["（"] + a_prof["punctuation_per_1k"]["）"]) / 2.0
            punct_deltas[k].append(a_rate - b_rate)

        for unit in _extract_deleted_units(before, after):
            del_counts[unit] += 1

    # Prefer longer multi-char phrases over their subsumed 2-char fragments when counts match
    min_pair_threshold = 2 if len(pairs) >= 2 else 1
    candidates = [
        (term, count)
        for term, count in del_counts.items()
        if count >= min_pair_threshold and len(term) >= 2
    ]
    candidates.sort(key=lambda item: (-item[1], -len(item[0]), item[0]))

    kept: list[tuple[str, int]] = []
    for term, count in candidates:
        if any(term != prev and term in prev and count <= prev_count for prev, prev_count in kept):
            continue
        kept.append((term, count))

    frequent_deletions = [{"term": t, "deleted_in_pairs": c} for t, c in kept[:12]]
    candidate_extra_banned = [t for t, _c in kept[:8]]

    patch_terms = ", ".join(json.dumps(t, ensure_ascii=False) for t in candidate_extra_banned)
    suggested_toml_patch = f"[linter]\nextra_banned = [{patch_terms}]\n"

    return {
        "pair_count": len(pairs),
        "avg_char_delta": round(sum(char_deltas) / len(pairs), 1),
        "avg_retention_ratio": round(sum(retentions) / len(pairs), 3),
        "clause_len_shift": round(sum(clause_shifts) / len(pairs), 2),
        "punctuation_shifts": {
            k: round(sum(vals) / len(vals), 2) for k, vals in punct_deltas.items()
        },
        "frequent_deletions": frequent_deletions,
        "candidate_extra_banned": candidate_extra_banned,
        "layer0_fixes": layer0_fixes,
        "slop_rule_fixes": slop_rule_fixes,
        "suggested_toml_patch": suggested_toml_patch,
    }


def format_learn_report(analysis: dict) -> str:
    """Render a human-readable Markdown summary and copy-paste replica.toml patch."""
    lines = [
        "# Replica Diff Learning Report",
        "",
        f"- **Edit pairs analyzed**: `{analysis['pair_count']}`",
        f"- **Average character delta**: `{analysis['avg_char_delta']}` chars (avg retention `{analysis['avg_retention_ratio']}`)",
        f"- **Median clause-length shift**: `{analysis['clause_len_shift']}` chars",
        "",
        "## Recurring Deleted Terms",
        "",
    ]
    if analysis["frequent_deletions"]:
        for item in analysis["frequent_deletions"]:
            lines.append(f"- `{item['term']}` (deleted across `{item['deleted_in_pairs']}` pairs)")
    else:
        lines.append("_No recurring deletions met the multi-pair threshold yet._")

    lines.extend(["", "## Punctuation Density Shift (per 1k chars)", ""])
    for mark, delta in analysis["punctuation_shifts"].items():
        sign = "+" if delta > 0 else ""
        lines.append(f"- `{mark}`: `{sign}{delta}/1k`")

    lines.extend(
        [
            "",
            "## Suggested `replica.toml` Patch (Review Before Applying)",
            "",
            "```toml",
            analysis["suggested_toml_patch"].rstrip(),
            "```",
        ]
    )
    return "\n".join(lines)


def _extract_content_text(content: object) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str) and item.strip():
                parts.append(item.strip())
            elif isinstance(item, dict) and item.get("type") in ("text", "input_text", "output_text"):
                txt = item.get("text")
                if isinstance(txt, str) and txt.strip():
                    parts.append(txt.strip())
        return "\n".join(parts).strip()
    return ""


def _parse_session_turns(jsonl_path: Path) -> list[tuple[str, str]]:
    """Extract normalized (role, text) turns from Claude Code, Codex CLI, or generic JSONL logs."""
    turns: list[tuple[str, str]] = []
    for raw in jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue

        role = ""
        text = ""
        # 1) Claude Code JSONL format: {"type": "user"|"assistant", "message": {"role": ..., "content": ...}}
        if isinstance(row.get("message"), dict):
            msg = row["message"]
            role = str(msg.get("role") or row.get("type") or "").lower()
            text = _extract_content_text(msg.get("content"))
        # 2) Codex CLI JSONL format: {"type": "response_item", "payload": {"role": ..., "content": [...]}}
        elif isinstance(row.get("payload"), dict) and row.get("payload", {}).get("role"):
            payload = row["payload"]
            role = str(payload.get("role", "")).lower()
            text = _extract_content_text(payload.get("content"))
        # 3) Generic chat JSONL: {"role": "user"|"assistant", "content": "..."}
        elif row.get("role"):
            role = str(row.get("role", "")).lower()
            text = _extract_content_text(row.get("content") or row.get("text"))

        if role in ("user", "assistant") and text:
            turns.append((role, text))
    return turns


def _is_system_injected_user_turn(text: str) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) > 800:
        return True
    low = stripped.lower()
    if any(low.startswith(prefix) for prefix in _SYSTEM_USER_PREFIXES):
        return True
    if stripped.startswith("{") and stripped.endswith("}"):
        return True
    return False


def _extract_explicit_rejected_terms(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for clause_m in _SESSION_REJECT_CLAUSE_RE.finditer(text):
        quoted_span = clause_m.group(1) or clause_m.group(2) or ""
        for q_m in _QUOTED_INNER_TOKEN_RE.finditer(quoted_span):
            raw = next((g for g in q_m.groups() if g is not None), "").strip()
            if not raw or raw.startswith("-") or raw.startswith("_"):
                continue
            low = raw.lower()
            if low in _CLI_OR_TECH_REJECT_STOP or raw in _DEFAULT_PAIR_STOPWORDS:
                continue
            if raw not in seen:
                seen.add(raw)
                found.append(raw)
    for m in _SESSION_CJK_UNQUOTED_REJECT_RE.finditer(text):
        raw = m.group(1).strip()
        if raw and raw not in _DEFAULT_PAIR_STOPWORDS and raw not in seen:
            seen.add(raw)
            found.append(raw)
    return found


def mine_session_corrections(
    source: Path,
    *,
    max_files: int = 50,
    bundle_dir: Path | None = None,
    apply: bool = False,
) -> dict:
    """Zero-friction feedback miner for Claude Code, Codex, and OMP JSONL sessions.

    Treats agent sessions as Tier-4 low-trust input medium (`base_trust_weight=0.25`, discounted
    to `0.15` when spoken/ASR fillers appear): filters runtime pseudo-user injections, sorts by
    newest mtime descending, requires prose/tone grounding to exclude coding-tool directives, and
    extracts candidate critique *intent* only (never L1 punctuation/cadence).
    """
    if not source.exists():
        raise FileNotFoundError(f"Session path not found: {source}")

    if source.is_file():
        files = [source]
    else:
        all_jsonl = [p for p in source.rglob("*.jsonl") if p.is_file()]
        all_jsonl.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        files = all_jsonl[:max_files]

    session_profile = INPUT_MEDIUM_PROFILES["agent_session"]
    base_weight = float(session_profile["trust_weight"])
    asr_weight = float(session_profile["asr_discounted_weight"])

    mined: list[dict] = []
    rejected_terms: Counter[str] = Counter()
    seen_reasons: set[str] = set()
    files_scanned = 0
    skipped_system_turns = 0
    asr_noisy_turns = 0

    for fp in files:
        if not fp.is_file():
            continue
        files_scanned += 1
        turns = _parse_session_turns(fp)
        for idx in range(1, len(turns)):
            prev_role, prev_text = turns[idx - 1]
            curr_role, curr_text = turns[idx]
            if prev_role != "assistant" or curr_role != "user":
                continue
            if _is_system_injected_user_turn(curr_text):
                skipped_system_turns += 1
                continue
            if len(prev_text) < 25:
                continue

            has_prose_anchor = bool(
                _SESSION_PROSE_ANCHOR_RE.search(curr_text)
                or _SESSION_PROSE_ANCHOR_RE.search(prev_text[:300])
            )
            has_non_prose_noise = bool(_SESSION_NON_PROSE_NOISE_RE.search(curr_text))
            is_strong_voice = bool(_SESSION_STRONG_VOICE_RE.search(curr_text))
            is_soft_sub = bool(_SESSION_SOFT_SUB_RE.search(curr_text))
            is_soft_struct = bool(_SESSION_SOFT_STRUCT_RE.search(curr_text))

            # Reject UI/archive/tooling false friends unless strong writing-voice cue is explicitly present
            if has_non_prose_noise and not (is_strong_voice and has_prose_anchor):
                continue

            # Layer-2 softer cues MUST have an explicit prose/document anchor
            matched_sub = is_soft_sub and has_prose_anchor
            matched_struct = is_soft_struct and has_prose_anchor
            matched_voice = is_strong_voice

            if not (matched_voice or matched_sub or matched_struct):
                continue

            category = "substance" if matched_sub else ("voice" if matched_voice else "structure")
            quoted_bad = _extract_explicit_rejected_terms(curr_text)
            for term in quoted_bad:
                rejected_terms[term] += 1

            asr_info = detect_asr_spoken_noise(curr_text)
            if asr_info["voice_asr_detected"]:
                asr_noisy_turns += 1
            trust_weight = asr_weight if asr_info["voice_asr_detected"] else base_weight

            # Confidence stays explicitly bounded well below Tier-1 curated email edits (1.0)
            confidence = trust_weight
            if quoted_bad:
                confidence += 0.15
            if has_prose_anchor:
                confidence += 0.10
            if matched_voice and not asr_info["voice_asr_detected"]:
                confidence += 0.05
            confidence = round(min(0.55, confidence), 2)

            compact_reason = _LOCAL_PATH_SANITIZE_RE.sub("[LOCAL_PATH]", re.sub(r"\s+", " ", curr_text).strip())[:220]
            compact_asst = _LOCAL_PATH_SANITIZE_RE.sub("[LOCAL_PATH]", re.sub(r"\s+", " ", prev_text).strip())[:140]
            dedup_key = f"{category}:{compact_reason.lower()}"
            if dedup_key in seen_reasons:
                continue
            seen_reasons.add(dedup_key)
            mined.append(
                {
                    "source_file": fp.name,
                    "source_medium": "agent_session",
                    "tier": session_profile["tier"],
                    "trust_weight": trust_weight,
                    "confidence": confidence,
                    "status": "candidate",
                    "extract_l1_cadence": False,
                    "voice_asr_detected": asr_info["voice_asr_detected"],
                    "asr_filler_hits": asr_info["filler_hits"],
                    "category": category,
                    "reason": compact_reason,
                    "bad_terms": quoted_bad,
                    "assistant_excerpt": compact_asst,
                }
            )

    mined.sort(key=lambda item: (-item["confidence"], item["source_file"]))

    applied_count = 0
    if apply and bundle_dir is not None and mined:
        for item in mined:
            add_critique(
                bundle_dir,
                category=item["category"],
                reason=f"[session candidate · conf={item['confidence']}] {item['reason']}",
                bad_span=", ".join(item["bad_terms"]) if item["bad_terms"] else item["assistant_excerpt"][:80],
                scene="all",
            )
            applied_count += 1

    top_banned = [term for term, _cnt in rejected_terms.most_common(12)]
    patch_terms = ", ".join(json.dumps(t, ensure_ascii=False) for t in top_banned)
    return {
        "source_medium": "agent_session",
        "tier": session_profile["tier"],
        "base_trust_weight": base_weight,
        "asr_discounted_weight": asr_weight,
        "extract_l1_cadence": False,
        "files_scanned": files_scanned,
        "skipped_system_turns": skipped_system_turns,
        "asr_noisy_turns": asr_noisy_turns,
        "corrections_found": len(mined),
        "applied_critiques": applied_count,
        "candidate_extra_banned": top_banned,
        "suggested_toml_patch": f"[linter]\nextra_banned = [{patch_terms}]\n",
        "corrections": mined,
    }


def format_session_learn_report(result: dict) -> str:
    """Render a privacy-safe Markdown summary of mined coding-agent correction turns."""
    lines = [
        "# Replica Session-Trace Learning Report (Tier-4 Candidate Signals)",
        "",
        f"- **Input medium**: `{result.get('source_medium', 'agent_session')}` (Tier `{result.get('tier', 4)}` · base trust `{result.get('base_trust_weight', 0.25)}` / ASR-discounted `{result.get('asr_discounted_weight', 0.15)}` · L1 cadence learning: `disabled`)",
        f"- **Session files scanned (newest first)**: `{result['files_scanned']}` | **System/runtime pseudo-turns filtered**: `{result.get('skipped_system_turns', 0)}`",
        f"- **Voice/structure/substance candidates mined**: `{result['corrections_found']}` (voice-ASR noisy: `{result.get('asr_noisy_turns', 0)}`)",
        f"- **Applied to `.replica/critiques.jsonl`**: `{result['applied_critiques']}`",
        "",
    ]
    if result["candidate_extra_banned"]:
        lines.append("## Explicitly Quoted Rejected Terms")
        lines.append("")
        lines.append(", ".join(f"`{t}`" for t in result["candidate_extra_banned"]))
        lines.append("")
    if result["corrections"]:
        lines.append("## Mined Candidate Precedents (Review Before Promoting to Tier-1 Rules)")
        lines.append("")
        for idx, item in enumerate(result["corrections"][:15], 1):
            asr_tag = " · `ASR-noisy`" if item.get("voice_asr_detected") else ""
            lines.append(
                f"{idx}. **[{item['category']} · conf={item['confidence']}{asr_tag}]** `{item['source_file']}` — {item['reason']}"
            )
        lines.append("")
    lines.extend(
        [
            "## Suggested `replica.toml` Patch",
            "",
            "```toml",
            result["suggested_toml_patch"].rstrip(),
            "```",
        ]
    )
    return "\n".join(lines)

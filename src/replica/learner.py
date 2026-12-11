"""Layer-4 Zero-friction diff learner extracting author habits from edits (stdlib-only)."""

from __future__ import annotations

import difflib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from .critique import add_critique
from .linter import DEFAULT_BUZZWORDS
from .stylometry import profile_texts

_DEFAULT_PAIR_STOPWORDS = frozenset({"我们", "一个", "这个", "那个", "可以", "就是", "进行", "通过"})
_SUBSTRING_CLEAN_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9_-]+")

_SESSION_VOICE_CUE_RE = re.compile(
    r"(?:AI\s*味|太\s*AI|机器味|太书面|太紧绷|太正式|不像我|口吻|语气|说人话|改轻松|太客套|自嗨|太吹|套话|"
    r"too\s+formal|too\s+stiff|too\s+robotic|sounds?\s+like\s+ai|ai\s*slop|sound\s+like\s+me|more\s+casual|less\s+salesy)",
    re.IGNORECASE,
)
_SESSION_STRUCT_CUE_RE = re.compile(
    r"(?:太长|啰嗦|精简|太散|压缩|分段|去掉废话|别铺垫|直接说重点|too\s+wordy|too\s+long|shorter|cut\s+the\s+fluff)",
    re.IGNORECASE,
)
_SESSION_SUB_CUE_RE = re.compile(
    r"(?:别吹|不要吹|没落地|没上线|归档|定级|外部锚|面试官看不懂|不要写|删掉这段|don't\s+hype|not\s+shipped|remove\s+this\s+claim)",
    re.IGNORECASE,
)
_SESSION_REJECT_QUOTE_RE = re.compile(
    r"(?:别用|不要用|去掉|删掉|禁用|replace|drop|avoid|don't\s+use)\s*[「『\"'“‘`]?([\u4e00-\u9fffA-Za-z0-9_-]{2,20})[」』\"'”’`]?",
    re.IGNORECASE,
)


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

    for pair in pairs:
        before = pair.get("before", "")
        after = pair.get("after", "")
        b_nws = len(re.sub(r"\s+", "", before))
        a_nws = len(re.sub(r"\s+", "", after))
        char_deltas.append(a_nws - b_nws)
        retentions.append(a_nws / max(1, b_nws))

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


def mine_session_corrections(
    source: Path,
    *,
    max_files: int = 50,
    bundle_dir: Path | None = None,
    apply: bool = False,
) -> dict:
    """Zero-friction feedback miner: extract style/voice/substance rejections from Claude Code or Codex JSONL sessions."""
    if not source.exists():
        raise FileNotFoundError(f"Session path not found: {source}")

    files = [source] if source.is_file() else sorted(source.rglob("*.jsonl"))[:max_files]
    mined: list[dict] = []
    rejected_terms: Counter[str] = Counter()
    seen_reasons: set[str] = set()
    files_scanned = 0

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
            # Skip short/non-prose assistant outputs (e.g., pure command echoes)
            if len(prev_text) < 25:
                continue

            is_sub = bool(_SESSION_SUB_CUE_RE.search(curr_text))
            is_voice = bool(_SESSION_VOICE_CUE_RE.search(curr_text))
            is_struct = bool(_SESSION_STRUCT_CUE_RE.search(curr_text))
            if not (is_sub or is_voice or is_struct):
                continue

            category = "substance" if is_sub else ("voice" if is_voice else "structure")
            quoted_bad = [
                m.group(1).strip()
                for m in _SESSION_REJECT_QUOTE_RE.finditer(curr_text)
                if m.group(1).strip() not in _DEFAULT_PAIR_STOPWORDS
            ]
            for term in quoted_bad:
                rejected_terms[term] += 1

            compact_reason = re.sub(r"\s+", " ", curr_text).strip()[:220]
            dedup_key = f"{category}:{compact_reason.lower()}"
            if dedup_key in seen_reasons:
                continue
            seen_reasons.add(dedup_key)
            mined.append(
                {
                    "source_file": fp.name,
                    "category": category,
                    "reason": compact_reason,
                    "bad_terms": quoted_bad,
                    "assistant_excerpt": re.sub(r"\s+", " ", prev_text).strip()[:140],
                }
            )

    applied_count = 0
    if apply and bundle_dir is not None and mined:
        for item in mined:
            add_critique(
                bundle_dir,
                category=item["category"],
                reason=item["reason"],
                bad_span=", ".join(item["bad_terms"]) if item["bad_terms"] else item["assistant_excerpt"][:80],
                scene="all",
            )
            applied_count += 1

    top_banned = [term for term, _cnt in rejected_terms.most_common(12)]
    patch_terms = ", ".join(json.dumps(t, ensure_ascii=False) for t in top_banned)
    return {
        "files_scanned": files_scanned,
        "corrections_found": len(mined),
        "applied_critiques": applied_count,
        "candidate_extra_banned": top_banned,
        "suggested_toml_patch": f"[linter]\nextra_banned = [{patch_terms}]\n",
        "corrections": mined,
    }


def format_session_learn_report(result: dict) -> str:
    """Render a privacy-safe Markdown summary of mined coding-agent correction turns."""
    lines = [
        "# Replica Session-Trace Learning Report",
        "",
        f"- **Session files scanned**: `{result['files_scanned']}`",
        f"- **Voice/structure/substance corrections mined**: `{result['corrections_found']}`",
        f"- **Applied to `.replica/critiques.jsonl`**: `{result['applied_critiques']}`",
        "",
    ]
    if result["candidate_extra_banned"]:
        lines.append("## Explicitly Rejected Terms")
        lines.append("")
        lines.append(", ".join(f"`{t}`" for t in result["candidate_extra_banned"]))
        lines.append("")
    if result["corrections"]:
        lines.append("## Mined Correction Precedents")
        lines.append("")
        for idx, item in enumerate(result["corrections"][:15], 1):
            lines.append(f"{idx}. **[{item['category']}]** `{item['source_file']}` — {item['reason']}")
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

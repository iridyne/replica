"""L1 stylometric profiler for Chinese and bilingual engineering prose (stdlib-only)."""

from __future__ import annotations

from email import policy as email_policy
from email.parser import BytesParser
import html
from html.parser import HTMLParser
import json
import mailbox
import re
import statistics
from pathlib import Path
from typing import Iterable

PUNCTUATION_KEYS = ("，", "。", "？", "！", "、", "；", "：", "——", "（", "）", "「", "」")
_URL_RE = re.compile(r"https?://[^\s<>\"'()（）\[\]【】，。；！？、：”’」』]+")
_ANTITHESIS_RE = re.compile(
    r"(?:(?:不是|并非|绝非)[^，。；\n]{1,24}[，,]\s*而是"
    r"|与其说[^，。；\n]{1,20}[，,]\s*不如说"
    r"|看似[^，。；\n]{1,20}[，,]\s*实则"
    r"|表面[^，。；\n]{1,20}[，,]\s*实际)"
)
_LIST_LINE_RE = re.compile(r"(?m)^(?:\d+[.、]|[-•*])\s+")
_OPEN_STIFF_PLEASANTRY_RE = re.compile(
    r"^\s*(?:您好|拜读|冒昧|打扰|尊敬的|敬启|Dear\b|Hope\s+this\s+finds|I\s+hope\s+you)",
    re.IGNORECASE,
)
_OPEN_DIRECT_GREETING_RE = re.compile(
    r"^\s*(?:你好|哈喽|嗨|早上好|下午好|Hi\b|Hey\b|Hello\b)",
    re.IGNORECASE,
)
_OPEN_EVIDENCE_RE = re.compile(r"^\s*(?:[\d$¥€]|v\d|PR\s*#|https?://|[a-zA-Z0-9_./-]+\.[a-z]{1,4}\b)")
_CLOSE_FORMAL_RE = re.compile(r"(?:祝好|顺颂商祺|期待(?:您的)?回复|此致敬礼|敬上|Best regards|Sincerely|Warm regards|Thanks in advance)[！!。\.\s]*$", re.IGNORECASE)
_CLOSE_ACTION_RE = re.compile(r"(?:[？?]|行吗|怎么样|怎么说|聊聊|看下|确认一下|let me know|works\?|thoughts\?)[！!。.\s]*$", re.IGNORECASE)

_CALIBRATED_MARKERS: tuple[str, ...] = (
    "大概率", "前提是", "仅在", "取决于", "实测", "目前", "暂时", "未验证", "待核", "样本", "边界", "假设",
    "currently", "measured", "scoped", "caveat", "assumption", "depends on", "baseline", "likely",
)
_ABSOLUTIST_MARKERS: tuple[str, ...] = (
    "必然", "彻底", "全面", "完美", "绝对", "颠覆", "极致", "革命性", "史无前例", "全方位", "无懈可击",
    "seamlessly", "transformative", "revolutionary", "unprecedented", "guarantee", "flawless",
)
# Closed-class discourse connectors only (never domain topic nouns)
_DISCOURSE_CONNECTORS: tuple[str, ...] = (
    "其实", "不过", "另外", "顺便", "具体来说", "先说结论", "所以", "但是", "如果", "直接", "反正", "实际上", "换句话说", "也就是说", "一方面", "另一方面",
    "however", "specifically", "instead", "otherwise", "basically", "short version", "also", "still",
)
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]")
_EN_ABBREV_RE = re.compile(
    r"(?:^|[\s(\[\"'])(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|etc|e\.g|i\.e|Fig|No|St|Inc|Ltd|Co|U\.S|U\.K|B\.Eng|M\.S|Ph\.D|[A-Z])$",
    re.IGNORECASE,
)
_EN_BOUNDARY_RE = re.compile(r"([.!?]+)(?=\s+(?:[\"'“”‘’(\[]?[A-Z0-9\u4e00-\u9fff])|\s*$)")


def split_sentences(text: str, *, min_non_ws: int = 4) -> list[str]:
    """Split Chinese, English, and bilingual prose into sentences without breaking dotted identifiers or decimals."""
    out: list[str] = []
    for raw_chunk in re.split(r"[。！？\n]+", text):
        chunk = raw_chunk.strip()
        if not chunk:
            continue
        start = 0
        for m in _EN_BOUNDARY_RE.finditer(chunk):
            punct = m.group(1)
            # Skip ellipses (...)
            if punct.startswith(".."):
                continue
            prefix = chunk[start : m.start()]
            # Skip leading numbered list markers like "1. " or "12. "
            if punct == "." and re.fullmatch(r"\s*\d{1,2}", prefix):
                continue
            # Skip common English abbreviations & single-letter initials
            if punct == "." and _EN_ABBREV_RE.search(prefix):
                continue
            seg = chunk[start : m.end()].strip()
            if len(re.sub(r"\s+", "", seg)) >= min_non_ws:
                out.append(seg)
            start = m.end()
        tail = chunk[start:].strip()
        if len(re.sub(r"\s+", "", tail)) >= min_non_ws:
            out.append(tail)
    return out


def effective_sentence_units(sentence: str) -> float:
    """Compute CJK-equivalent sentence length (1 CJK char = 1.0 unit, 1 non-CJK non-ws char = 0.42 unit)."""
    non_ws = re.sub(r"\s+", "", sentence)
    if not non_ws:
        return 0.0
    cjk = len(_CJK_CHAR_RE.findall(non_ws))
    other = len(non_ws) - cjk
    return cjk + 0.42 * other


def _strip_html_content(block: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", block, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


class _MemoHTMLParser(HTMLParser):
    """Extract individual note bodies from exported note HTML (e.g., Flomo/Notion) handling nested tags."""

    def __init__(self) -> None:
        super().__init__()
        self.memos: list[str] = []
        self._in_content = False
        self._depth = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        cls = (dict(attrs).get("class") or "").split()
        if not self._in_content and tag == "div" and "content" in cls:
            self._in_content = True
            self._depth = 1
            self._buf = []
            return
        if self._in_content:
            if tag == "div":
                self._depth += 1
            elif tag == "br":
                self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if not self._in_content:
            return
        if tag in ("p", "li"):
            self._buf.append("\n")
        elif tag == "div":
            self._depth -= 1
            if self._depth == 0:
                self._in_content = False
                text = html.unescape("".join(self._buf)).strip()
                text = re.sub(r"\n{3,}", "\n\n", text)
                if text:
                    self.memos.append(text)
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_content:
            self._buf.append(data)


_EMAIL_REPLY_SPLIT_RE = re.compile(
    r"(?m)^(?:On\s+.{4,80}\s+wrote:\s*$|-{2,}\s*(?:Original Message|Forwarded message|原始邮件)\s*-{2,}\s*$|发件人[：:]|From[：:])"
)


def _strip_email_reply_quotes(text: str) -> str:
    """Drop quoted reply chains and forwarded original messages so only the author's own words remain."""
    m = _EMAIL_REPLY_SPLIT_RE.search(text)
    if m and m.start() > 0:
        text = text[: m.start()]
    kept = [ln for ln in text.splitlines() if not ln.lstrip().startswith(">")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def _extract_email_message_body(msg) -> str:
    parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == "attachment":
                continue
            ctype = part.get_content_type()
            if ctype == "text/plain":
                content = part.get_content()
                if isinstance(content, str) and content.strip():
                    parts.append(content.strip())
        if not parts:
            for part in msg.walk():
                if part.get_content_disposition() == "attachment":
                    continue
                if part.get_content_type() == "text/html":
                    content = part.get_content()
                    if isinstance(content, str) and content.strip():
                        parts.append(_strip_html_content(content))
    else:
        content = msg.get_content()
        if isinstance(content, str) and content.strip():
            body = _strip_html_content(content) if msg.get_content_type() == "text/html" else content.strip()
            if body:
                parts.append(body)
    joined = "\n\n".join(parts).strip()
    return _strip_email_reply_quotes(joined) if joined else ""


def _flatten_chat_text(raw_val) -> str:
    if isinstance(raw_val, str):
        return raw_val.strip()
    if isinstance(raw_val, list):
        chunks: list[str] = []
        for item in raw_val:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                chunks.append(item["text"])
        return "".join(chunks).strip()
    return ""


def _parse_chat_json(raw: str, *, author_filter: str = "") -> list[str]:
    """Extract outgoing prose messages from Telegram Desktop result.json or generic chat export JSON."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []

    messages = data.get("messages") if isinstance(data, dict) else (data if isinstance(data, list) else None)
    if not isinstance(messages, list):
        return []

    needle = author_filter.strip().lower()
    out: list[str] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        msg_type = item.get("type")
        if isinstance(msg_type, str) and msg_type not in ("message", "text", ""):
            continue
        sender = str(
            item.get("from")
            or item.get("sender")
            or item.get("author")
            or item.get("user")
            or ""
        ).strip()
        if needle and (not sender or needle not in sender.lower()):
            continue
        txt = _flatten_chat_text(item.get("text") or item.get("content") or item.get("message") or "")
        if not txt:
            continue
        no_url = _URL_RE.sub("", txt).strip()
        if len(re.sub(r"\s+", "", no_url)) < 8:
            continue
        out.append(txt)
    return out


def parse_corpus_file(path: Path, *, author_filter: str = "") -> list[str]:
    """Load documents from .md, .txt, .jsonl, .json (chat export), .eml, .mbox, or note .html files."""
    suffix = path.suffix.lower()
    if suffix == ".eml":
        msg = BytesParser(policy=email_policy.default).parsebytes(path.read_bytes())
        body = _extract_email_message_body(msg)
        return [body] if body else []

    if suffix == ".mbox":
        docs: list[str] = []
        needle = author_filter.strip().lower()
        mbox = mailbox.mbox(str(path), factory=lambda fp: BytesParser(policy=email_policy.default).parse(fp))
        try:
            for msg in mbox:
                if needle:
                    from_hdr = str(msg.get("From") or "").lower()
                    if needle not in from_hdr:
                        continue
                body = _extract_email_message_body(msg)
                if body:
                    docs.append(body)
        finally:
            mbox.close()
        return docs

    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix in (".html", ".htm"):
        parser = _MemoHTMLParser()
        parser.feed(raw)
        if parser.memos:
            return parser.memos
        body = _strip_html_content(raw)
        return [body] if body else []

    if suffix == ".json":
        return _parse_chat_json(raw, author_filter=author_filter)

    if suffix == ".jsonl":
        docs = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            txt = row.get("text") or row.get("final") or row.get("original") or ""
            if isinstance(txt, str) and txt.strip():
                docs.append(txt.strip())
        return docs

    stripped = raw.strip()
    return [stripped] if stripped else []


def profile_texts(texts: Iterable[str]) -> dict:
    """Compute privacy-safe L1 metrics normalized per 1,000 non-whitespace characters."""
    docs = [t for t in texts if t and t.strip()]
    joined = "\n".join(docs)
    non_ws = re.sub(r"\s+", "", joined)
    total_chars = len(non_ws)
    scale = 1000.0 / total_chars if total_chars else 0.0

    # Strip URLs and inline hashtags before measuring prose sentence/clause cadence.
    cleaned = _URL_RE.sub("", joined)
    cleaned = re.sub(r"#[^\s#]+", "", cleaned)

    sentences = split_sentences(cleaned, min_non_ws=4)
    sent_lens = [len(re.sub(r"\s+", "", s)) for s in sentences]

    if sent_lens:
        sent_med = statistics.median(sent_lens)
        sent_mean = statistics.mean(sent_lens)
        sent_sd = statistics.stdev(sent_lens) if len(sent_lens) >= 2 else 0.0
        burstiness = (sent_sd - sent_mean) / (sent_sd + sent_mean) if (sent_sd + sent_mean) > 0 else 0.0
    else:
        sent_med = sent_mean = sent_sd = burstiness = 0.0

    clause_sents = split_sentences(cleaned, min_non_ws=2)
    clauses: list[str] = []
    for sent in clause_sents:
        for part in re.split(r"[，；：,;]+", sent):
            part_s = part.strip()
            if len(re.sub(r"\s+", "", part_s)) >= 2:
                clauses.append(part_s)
    clause_lens = [len(re.sub(r"\s+", "", c)) for c in clauses]
    clause_lens = [n for n in clause_lens if n >= 2]
    clause_med = statistics.median(clause_lens) if clause_lens else 0.0
    clause_mean = statistics.mean(clause_lens) if clause_lens else 0.0

    list_docs = sum(1 for d in docs if _LIST_LINE_RE.search(d))
    list_doc_pct = round(list_docs * 100.0 / len(docs), 2) if docs else 0.0

    ascii_letters = len(re.findall(r"[A-Za-z]", non_ws))
    ascii_pct = round(ascii_letters * 100.0 / total_chars, 2) if total_chars else 0.0

    antithesis_hits = len(_ANTITHESIS_RE.findall(cleaned))
    punct_per_1k = {p: round(joined.count(p) * scale, 2) for p in PUNCTUATION_KEYS}

    # --- L2 Discourse & Rhetorical Structure ---
    para_counts: list[int] = []
    sents_per_para: list[int] = []
    open_counts = {
        "stiff_pleasantry": 0,
        "direct_greeting": 0,
        "evidence_or_number": 0,
        "question": 0,
        "direct_statement": 0,
    }
    close_counts = {"formal_signoff": 0, "action_or_question": 0, "abrupt_statement": 0}
    for doc in docs:
        paras = [p.strip() for p in re.split(r"\n\s*\n", doc.strip()) if p.strip()]
        if not paras:
            continue
        para_counts.append(len(paras))
        for p in paras:
            ps = split_sentences(_URL_RE.sub("", p), min_non_ws=4)
            sents_per_para.append(max(1, len(ps)))
        first_line = paras[0].splitlines()[0].strip()
        if _OPEN_STIFF_PLEASANTRY_RE.search(first_line):
            open_counts["stiff_pleasantry"] += 1
        elif _OPEN_DIRECT_GREETING_RE.search(first_line):
            open_counts["direct_greeting"] += 1
        elif first_line.endswith(("?", "？")):
            open_counts["question"] += 1
        elif _OPEN_EVIDENCE_RE.search(first_line):
            open_counts["evidence_or_number"] += 1
        else:
            open_counts["direct_statement"] += 1

        last_line = paras[-1].splitlines()[-1].strip()
        if _CLOSE_FORMAL_RE.search(last_line):
            close_counts["formal_signoff"] += 1
        elif _CLOSE_ACTION_RE.search(last_line):
            close_counts["action_or_question"] += 1
        else:
            close_counts["abrupt_statement"] += 1

    question_marks = len(re.findall(r"[？?]+", cleaned))
    question_pct = round(min(100.0, question_marks * 100.0 / len(sentences)), 1) if sentences else 0.0
    dominant_opening = max(open_counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if docs else "direct_statement"
    dominant_closing = max(close_counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if docs else "abrupt_statement"

    discourse_l2 = {
        "paragraphs_per_doc_median": round(float(statistics.median(para_counts)), 1) if para_counts else 0.0,
        "sentences_per_paragraph_median": round(float(statistics.median(sents_per_para)), 1) if sents_per_para else 0.0,
        "question_sentence_pct": question_pct,
        "dominant_opening": dominant_opening,
        "dominant_closing": dominant_closing,
        "opening_counts": open_counts,
        "closing_counts": close_counts,
    }

    # --- L3 Epistemic Stance & Author Discourse Delta ---
    lowered = cleaned.lower()
    cal_hits = 0
    for marker in _CALIBRATED_MARKERS:
        if marker.isascii():
            cal_hits += len(re.findall(rf"\b{re.escape(marker)}\b", lowered))
        else:
            cal_hits += cleaned.count(marker)
    abs_hits = 0
    for marker in _ABSOLUTIST_MARKERS:
        if marker.isascii():
            abs_hits += len(re.findall(rf"\b{re.escape(marker)}\b", lowered))
        else:
            abs_hits += cleaned.count(marker)

    conn_counts: list[tuple[str, int, float]] = []
    for conn in _DISCOURSE_CONNECTORS:
        cnt = len(re.findall(rf"\b{re.escape(conn)}\b", lowered)) if conn.isascii() else cleaned.count(conn)
        if cnt >= 2:
            conn_counts.append((conn, cnt, round(cnt * scale, 2)))
    conn_counts.sort(key=lambda item: (-item[2], -item[1], item[0]))

    stance_l3 = {
        "calibrated_hedges_per_1k": round(cal_hits * scale, 2),
        "absolutist_hype_per_1k": round(abs_hits * scale, 2),
        "calibration_ratio": round(cal_hits / (cal_hits + abs_hits), 3) if (cal_hits + abs_hits) > 0 else None,
        "signature_connectors": [
            {"term": t, "count": c, "per_1k": r} for t, c, r in conn_counts[:6]
        ],
    }

    return {
        "doc_count": len(docs),
        "non_ws_chars": total_chars,
        "sentence_count": len(sent_lens),
        "sentence_len_median": round(float(sent_med), 2),
        "sentence_len_mean": round(float(sent_mean), 2),
        "sentence_len_stdev": round(float(sent_sd), 2),
        "burstiness_b": round(float(burstiness), 3),
        "clause_len_median": round(float(clause_med), 2),
        "clause_len_mean": round(float(clause_mean), 2),
        "list_doc_pct": list_doc_pct,
        "ascii_letter_pct": ascii_pct,
        "antithesis_per_1k": round(antithesis_hits * scale, 2),
        "punctuation_per_1k": punct_per_1k,
        "discourse_l2": discourse_l2,
        "stance_l3": stance_l3,
    }


def cadence_distance(candidate_profile: dict, reference_profile: dict) -> float:
    """Compute bounded normalized L1+L2 stylistic distance to a held-out author baseline (0.0 = identical)."""
    if not candidate_profile.get("non_ws_chars") or not reference_profile.get("non_ws_chars"):
        return 1.0

    def _rel(a: float, b: float, floor: float) -> float:
        denom = max(floor, abs(b))
        return min(2.0, abs(a - b) / denom)

    c_p = candidate_profile.get("punctuation_per_1k") or {}
    r_p = reference_profile.get("punctuation_per_1k") or {}
    c_l2 = candidate_profile.get("discourse_l2") or {}
    r_l2 = reference_profile.get("discourse_l2") or {}

    diffs = [
        _rel(float(candidate_profile.get("sentence_len_median", 0.0)), float(reference_profile.get("sentence_len_median", 0.0)), 12.0),
        _rel(float(candidate_profile.get("clause_len_median", 0.0)), float(reference_profile.get("clause_len_median", 0.0)), 6.0),
        _rel(float(candidate_profile.get("ascii_letter_pct", 0.0)), float(reference_profile.get("ascii_letter_pct", 0.0)), 15.0),
        _rel(float(c_p.get("，", 0.0)), float(r_p.get("，", 0.0)), 15.0),
        _rel(float(c_p.get("。", 0.0)), float(r_p.get("。", 0.0)), 10.0),
        _rel(float(c_l2.get("question_sentence_pct", 0.0)), float(r_l2.get("question_sentence_pct", 0.0)), 15.0),
    ]
    return round(sum(diffs) / len(diffs), 3)


def format_markdown_report(profile: dict, label: str) -> str:
    """Render a compact Markdown L1 report from profile_texts()."""
    p = profile["punctuation_per_1k"]
    lines = [
        f"# L1 Stylometric Profile: {label}",
        "",
        f"- Docs: `{profile['doc_count']}` | Non-whitespace chars: `{profile['non_ws_chars']}` | Sentences (`>=4` chars): `{profile['sentence_count']}`",
        f"- Sentence length (median / mean / SD): `{profile['sentence_len_median']}` / `{profile['sentence_len_mean']}` / `{profile['sentence_len_stdev']}` | Burstiness `B`: `{profile['burstiness_b']}`",
        f"- Clause length (median / mean): `{profile['clause_len_median']}` / `{profile['clause_len_mean']}`",
        f"- List doc rate: `{profile['list_doc_pct']}%` | ASCII letter share: `{profile['ascii_letter_pct']}%` | `不是…而是…`: `{profile['antithesis_per_1k']}/1k`",
        "",
        "## Punctuation per 1,000 non-whitespace chars",
        "",
        "| Mark | Rate (/1k) |",
        "|---|---:|",
    ]
    for mark in PUNCTUATION_KEYS:
        lines.append(f"| `{mark}` | `{p[mark]}` |")
    return "\n".join(lines)

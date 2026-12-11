"""L1 stylometric profiler for Chinese and bilingual engineering prose (stdlib-only)."""

from __future__ import annotations

from email import policy as email_policy
from email.parser import BytesParser
import html
from html.parser import HTMLParser
import json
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


def parse_corpus_file(path: Path) -> list[str]:
    """Load documents from .md, .txt, .jsonl, .eml, or exported note .html files."""
    suffix = path.suffix.lower()
    if suffix == ".eml":
        msg = BytesParser(policy=email_policy.default).parsebytes(path.read_bytes())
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
        return [joined] if joined else []

    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix in (".html", ".htm"):
        parser = _MemoHTMLParser()
        parser.feed(raw)
        if parser.memos:
            return parser.memos
        body = _strip_html_content(raw)
        return [body] if body else []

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

    clauses = [c.strip() for c in re.split(r"[，。！？；：\n]+", cleaned) if len(c.strip()) >= 2]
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
    }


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

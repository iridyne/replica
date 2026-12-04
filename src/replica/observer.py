"""Bug-fixed original -> final JSONL edit-diff observer (zero truncation, stdlib-only)."""

from __future__ import annotations

import datetime
import difflib
import hashlib
import json
from pathlib import Path

VALID_BUCKETS = ("fact", "voice", "slop")


def _content_md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


def _make_entry_id(text: str, timestamp: str) -> str:
    return hashlib.sha256(f"{timestamp}\n{text}".encode("utf-8")).hexdigest()[:10]


def _append_jsonl(ledger: Path, record: dict) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def record_original(ledger: Path, text: str, *, register: str, label: str = "") -> dict:
    """Record a full untruncated Stage-1 draft before human editing."""
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    entry = {
        "kind": "original",
        "entry_id": _make_entry_id(text, ts),
        "content_hash": _content_md5(text),
        "register": register,
        "label": label,
        "timestamp": ts,
        "char_len": len(text),
        "text": text,
    }
    _append_jsonl(ledger, entry)
    return entry


def record_final(
    ledger: Path,
    entry_id: str,
    final_text: str,
    *,
    bucket: str = "voice",
    note: str = "",
) -> dict:
    """Pair a human-edited final draft with its matching original entry."""
    if bucket not in VALID_BUCKETS:
        raise ValueError(f"bucket must be one of {VALID_BUCKETS}, got {bucket!r}")
    if not ledger.exists():
        raise FileNotFoundError(f"Ledger not found: {ledger}")

    original_entry = None
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") == "original" and row.get("entry_id") == entry_id:
            original_entry = row
            break
    if original_entry is None:
        raise KeyError(f"Original entry_id not found in ledger: {entry_id}")

    orig_text = original_entry["text"]
    no_change = orig_text == final_text
    diff_lines = list(
        difflib.unified_diff(
            orig_text.splitlines(),
            final_text.splitlines(),
            fromfile="original",
            tofile="final",
            lineterm="",
        )
    )
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    pair = {
        "kind": "final",
        "entry_id": entry_id,
        "register": original_entry["register"],
        "bucket": bucket,
        "note": note,
        "timestamp": ts,
        "no_change": no_change,
        "orig_hash": original_entry["content_hash"],
        "final_hash": _content_md5(final_text),
        "char_delta": len(final_text) - len(orig_text),
        "diff": diff_lines,
        "text": final_text,
    }
    _append_jsonl(ledger, pair)
    return pair


def summarize_ledger(ledger: Path) -> dict:
    """Summarize paired original -> final records and bucket counts."""
    if not ledger.exists():
        return {"originals": 0, "finals": 0, "no_change": 0, "buckets": {}}

    originals = 0
    finals = []
    buckets: dict[str, int] = {}
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") == "original":
            originals += 1
        elif row.get("kind") == "final":
            finals.append(row)
            b = row.get("bucket", "voice")
            buckets[b] = buckets.get(b, 0) + 1

    no_change = sum(1 for r in finals if r.get("no_change"))
    return {
        "originals": originals,
        "finals": len(finals),
        "no_change": no_change,
        "buckets": buckets,
    }

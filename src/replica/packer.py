"""Layer-2 Scene & Audience Compiler + RFC-5545 calendar analyzer (stdlib-only)."""

from __future__ import annotations

import datetime
import os
import re
import tomllib
from pathlib import Path

from .critique import format_critiques_markdown, load_critiques
from .linter import REGISTER_L1_LIMITS, load_personal_lexicon, load_privacy_config

VALID_SCENES = ("sms", "email", "speech", "calendar")
SCENE_TO_REGISTER = {
    "sms": "sms",
    "email": "email",
    "speech": "speech",
    "calendar": "general",
}

_PRIVATE_BLOCK_RE = re.compile(
    r"<!--\s*private:start\s*-->[\s\S]*?<!--\s*private:end\s*-->",
    re.IGNORECASE,
)
_VIS_COMMENT_RE = re.compile(r"^\s*<!--\s*visibility\s*:\s*(public|work|private)\s*-->\s*$", re.IGNORECASE)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_HEADING_PRIVATE_TAG_RE = re.compile(r"(?:\[(?:visibility:\s*)?private\]|\(private\))\s*$", re.IGNORECASE)


def find_replica_bundle(start_dir: Path | None = None) -> Path:
    """Auto-discover a .replica/ bundle via REPLICA_HOME, CWD parents, or ~/.replica."""
    env_home = os.environ.get("REPLICA_HOME", "").strip()
    if env_home:
        candidate = Path(env_home).expanduser().resolve()
        if candidate.is_dir():
            return candidate
        raise FileNotFoundError(f"REPLICA_HOME points to a missing directory: {candidate}")

    cwd = (start_dir or Path.cwd()).resolve()
    for directory in (cwd, *cwd.parents):
        candidate = directory / ".replica"
        if candidate.is_dir():
            return candidate

    home_bundle = Path.home() / ".replica"
    if home_bundle.is_dir():
        return home_bundle

    raise FileNotFoundError(
        "No .replica/ bundle found (checked REPLICA_HOME, CWD parents, ~/.replica). Run `replica quickstart` first."
    )


def strip_private_sections(markdown_text: str, *, allow_private: bool = False) -> tuple[str, int]:
    """Remove private-tier Markdown sections and inline private blocks unless allow_private is True."""
    if allow_private or not markdown_text:
        return markdown_text, 0

    stripped_count = 0

    def _count_sub(_match: re.Match[str]) -> str:
        nonlocal stripped_count
        stripped_count += 1
        return ""

    text = _PRIVATE_BLOCK_RE.sub(_count_sub, markdown_text)
    out_lines: list[str] = []
    pending_vis: str | None = None
    skip_level: int | None = None
    in_fence = False

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            if skip_level is None:
                out_lines.append(line)
            continue

        if not in_fence:
            m_vis = _VIS_COMMENT_RE.match(line)
            if m_vis:
                vis = m_vis.group(1).lower()
                if vis == "private":
                    pending_vis = "private"
                    if skip_level is None:
                        skip_level = 99
                        stripped_count += 1
                else:
                    pending_vis = vis
                    skip_level = None
                continue

            m_head = _HEADING_RE.match(line)
            if m_head:
                level = len(m_head.group(1))
                is_heading_private = bool(_HEADING_PRIVATE_TAG_RE.search(m_head.group(2)))
                if pending_vis == "private" or is_heading_private:
                    if skip_level is None:
                        stripped_count += 1
                    skip_level = level
                    pending_vis = None
                    continue
                if skip_level is not None and (level <= skip_level or pending_vis in ("public", "work")):
                    skip_level = None
                pending_vis = None
            elif pending_vis is not None and line.strip():
                pending_vis = None

        if skip_level is not None:
            continue
        out_lines.append(line)

    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    return (cleaned + "\n" if cleaned else ""), stripped_count


def _unescape_ics_text(val: str) -> str:
    return (
        val.replace("\\n", " ")
        .replace("\\N", " ")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_ics_dt(raw: str, params: list[str]) -> tuple[str, int, bool]:
    val = raw.strip()
    is_date = any(p.upper() == "VALUE=DATE" for p in params) or bool(re.fullmatch(r"\d{8}", val))
    if is_date:
        m = re.match(r"(\d{4})(\d{2})(\d{2})", val)
        if not m:
            raise ValueError(f"Unsupported ICS date: {raw!r}")
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", 0, True

    m = re.match(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?(Z)?", val)
    if not m:
        raise ValueError(f"Unsupported ICS datetime: {raw!r}")
    date_str = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    minutes = int(m.group(4)) * 60 + int(m.group(5))
    return date_str, minutes, False


def _parse_ics_duration_minutes(raw: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", raw.strip().upper())
    if not m:
        return 30
    days = int(m.group(1) or 0)
    hours = int(m.group(2) or 0)
    mins = int(m.group(3) or 0)
    return days * 1440 + hours * 60 + mins


def _fmt_hhmm(minutes: int) -> str:
    clamped = max(0, min(1440, minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _parse_hhmm(hhmm: str) -> int:
    hh, mm = hhmm.strip().split(":", 1)
    return int(hh) * 60 + int(mm)


def parse_ics(ics_path: Path) -> list[dict]:
    """Parse VEVENT entries from an RFC-5545 .ics file using only the Python stdlib."""
    raw = ics_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    unfolded = re.sub(r"\n[ \t]", "", raw)

    events: list[dict] = []
    current: dict | None = None

    for line in unfolded.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        upper = stripped.upper()
        if upper == "BEGIN:VEVENT":
            current = {"attendees": []}
            continue
        if upper == "END:VEVENT":
            if current and current.get("date"):
                if "end_min" not in current:
                    if current.get("all_day"):
                        current["end_min"] = 1440
                    else:
                        dur = current.pop("_duration_min", 30)
                        current["end_min"] = min(1440, current["start_min"] + dur)
                else:
                    current.pop("_duration_min", None)
                current["start"] = "ALL-DAY" if current.get("all_day") else _fmt_hhmm(current["start_min"])
                current["end"] = "ALL-DAY" if current.get("all_day") else _fmt_hhmm(current["end_min"])
                current.setdefault("summary", "(Untitled Event)")
                current.setdefault("location", "")
                current.setdefault("status", "CONFIRMED")
                events.append(current)
            current = None
            continue
        if current is None or ":" not in line:
            continue

        left, _, value = line.partition(":")
        parts = left.split(";")
        prop = parts[0].strip().upper()
        params = parts[1:]

        if prop == "SUMMARY":
            current["summary"] = _unescape_ics_text(value)
        elif prop == "LOCATION":
            current["location"] = _unescape_ics_text(value)
        elif prop == "STATUS":
            current["status"] = value.strip().upper()
        elif prop == "DTSTART":
            date_str, start_min, all_day = _parse_ics_dt(value, params)
            current["date"] = date_str
            current["start_min"] = start_min
            current["all_day"] = all_day
        elif prop == "DTEND":
            _end_date, end_min, end_all_day = _parse_ics_dt(value, params)
            current["end_min"] = 1440 if (end_all_day or current.get("all_day")) else end_min
        elif prop == "DURATION":
            current["_duration_min"] = _parse_ics_duration_minutes(value)
        elif prop == "ATTENDEE":
            cleaned = value.strip()
            if cleaned.lower().startswith("mailto:"):
                cleaned = cleaned[7:]
            cn = next((p[3:].strip('"') for p in params if p.upper().startswith("CN=")), "")
            entry = f"{cn} <{cleaned}>" if cn and cleaned else (cn or cleaned)
            if entry:
                current["attendees"].append(entry)

    events.sort(key=lambda e: (e["date"], e["start_min"], e["end_min"], e["summary"]))
    return events


def analyze_calendar(
    events: list[dict],
    *,
    target_date: str | None = None,
    prefs: dict | None = None,
) -> dict:
    """Compute conflicts, focus-block overlaps, and buffered free slots for a day."""
    sched = (prefs or {}).get("schedule") if (prefs and "schedule" in prefs) else (prefs or {})
    work_hours = sched.get("work_hours") or ["09:30", "18:30"]
    buffer_minutes = int(sched.get("buffer_minutes", 15))
    focus_blocks_raw = sched.get("focus_blocks") or []
    timezone = str(sched.get("timezone") or "Asia/Shanghai")

    w_start = _parse_hhmm(str(work_hours[0]))
    w_end = _parse_hhmm(str(work_hours[1]))

    active_all = [e for e in events if e.get("status", "CONFIRMED") != "CANCELLED"]
    chosen_date = target_date or (active_all[0]["date"] if active_all else "")
    day_events = [e for e in active_all if e["date"] == chosen_date] if chosen_date else []
    timed = sorted((e for e in day_events if not e.get("all_day")), key=lambda e: (e["start_min"], e["end_min"]))

    conflicts: list[dict] = []
    for i, first in enumerate(timed):
        for second in timed[i + 1 :]:
            if second["start_min"] < first["end_min"]:
                conflicts.append(
                    {
                        "type": "overlap",
                        "events": [first["summary"], second["summary"]],
                        "window": f"{first['start']}-{first['end']} vs {second['start']}-{second['end']}",
                    }
                )
            elif 0 <= (second["start_min"] - first["end_min"]) < buffer_minutes:
                conflicts.append(
                    {
                        "type": "tight_buffer",
                        "gap_minutes": second["start_min"] - first["end_min"],
                        "required_minutes": buffer_minutes,
                        "events": [first["summary"], second["summary"]],
                        "window": f"{first['end']} -> {second['start']}",
                    }
                )

    focus_violations: list[dict] = []
    for block in focus_blocks_raw:
        if "-" not in str(block):
            continue
        f_a, f_b = str(block).split("-", 1)
        f_start, f_end = _parse_hhmm(f_a), _parse_hhmm(f_b)
        for ev in timed:
            if ev["start_min"] < f_end and ev["end_min"] > f_start:
                focus_violations.append(
                    {
                        "focus_block": str(block),
                        "event": ev["summary"],
                        "window": f"{ev['start']}-{ev['end']}",
                    }
                )

    # Merge buffered busy windows inside [w_start, w_end]
    busy: list[tuple[int, int]] = []
    for ev in timed:
        pad_start = max(w_start, ev["start_min"] - (buffer_minutes if ev["start_min"] > w_start else 0))
        pad_end = min(w_end, ev["end_min"] + (buffer_minutes if ev["end_min"] < w_end else 0))
        if pad_end <= w_start or pad_start >= w_end:
            continue
        if busy and pad_start <= busy[-1][1]:
            busy[-1] = (busy[-1][0], max(busy[-1][1], pad_end))
        else:
            busy.append((pad_start, pad_end))

    free_slots: list[dict] = []
    cursor = w_start
    for b_start, b_end in busy:
        if b_start - cursor >= 15:
            free_slots.append({"start": _fmt_hhmm(cursor), "end": _fmt_hhmm(b_start), "minutes": b_start - cursor})
        cursor = max(cursor, b_end)
    if w_end - cursor >= 15:
        free_slots.append({"start": _fmt_hhmm(cursor), "end": _fmt_hhmm(w_end), "minutes": w_end - cursor})

    return {
        "date": chosen_date,
        "timezone": timezone,
        "work_hours": [str(work_hours[0]), str(work_hours[1])],
        "buffer_minutes": buffer_minutes,
        "events": day_events,
        "conflicts": conflicts,
        "focus_violations": focus_violations,
        "free_slots": free_slots,
    }


def _slice_h2_sections(md_text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_title = ""
    buf: list[str] = []
    for line in md_text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current_title:
                sections.append((current_title, "\n".join(buf).strip()))
            current_title = m.group(1).strip()
            buf = []
        elif current_title:
            buf.append(line)
    if current_title:
        sections.append((current_title, "\n".join(buf).strip()))
    return sections


def _extract_exemplars_from_card(card_text: str, *, target_register: str, limit: int) -> list[str]:
    if not card_text or limit <= 0:
        return []
    blocks: list[tuple[int, str]] = []
    cur_head = ""
    cur_body: list[str] = []
    for line in card_text.splitlines():
        if line.startswith("### E"):
            if cur_head and cur_body:
                score = 2 if f"`{target_register}`" in cur_head else 1
                blocks.append((score, cur_head + "\n" + "\n".join(cur_body).strip()))
            cur_head = line.strip()
            cur_body = []
        elif line.startswith("## ") and cur_head:
            score = 2 if f"`{target_register}`" in cur_head else 1
            blocks.append((score, cur_head + "\n" + "\n".join(cur_body).strip()))
            cur_head = ""
            cur_body = []
        elif cur_head and line.strip():
            cur_body.append(line)
    if cur_head and cur_body:
        score = 2 if f"`{target_register}`" in cur_head else 1
        blocks.append((score, cur_head + "\n" + "\n".join(cur_body).strip()))

    blocks.sort(key=lambda item: -item[0])
    return [text for _, text in blocks[:limit]]


def _read_and_filter(path: Path, *, allow_private: bool) -> tuple[str, int]:
    if not path.exists():
        return "", 0
    return strip_private_sections(path.read_text(encoding="utf-8"), allow_private=allow_private)


def pack_scene(
    bundle_dir: Path,
    *,
    scene: str,
    to: str = "",
    topic: str = "",
    ics_path: Path | None = None,
    date: str | None = None,
    allow_private: bool = False,
    max_exemplars: int = 3,
) -> dict:
    """Compile a minimal privacy-filtered scene packet from a .replica/ bundle."""
    if scene not in VALID_SCENES:
        raise ValueError(f"Unknown scene {scene!r}; expected one of {VALID_SCENES}")
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    register = SCENE_TO_REGISTER[scene]
    limits = REGISTER_L1_LIMITS[register]

    identity_txt, c_id = _read_and_filter(bundle_dir / "identity.md", allow_private=allow_private)
    projects_txt, c_proj = _read_and_filter(bundle_dir / "memory" / "projects.md", allow_private=allow_private)
    people_txt, c_ppl = _read_and_filter(bundle_dir / "memory" / "people.md", allow_private=allow_private)
    card_txt, c_card = _read_and_filter(bundle_dir / "voice-card.md", allow_private=allow_private)
    stripped_total = c_id + c_proj + c_ppl + c_card

    prefs: dict = {}
    prefs_path = bundle_dir / "memory" / "prefs.toml"
    if prefs_path.exists():
        prefs = tomllib.loads(prefs_path.read_text(encoding="utf-8"))

    privacy_cfg = {"blocked_terms": [], "blocked_patterns": [], "allow_private_sections": False}
    privacy_path = bundle_dir / "privacy.toml"
    if privacy_path.exists():
        privacy_cfg = load_privacy_config(privacy_path)

    lexicon_cfg = {"active": False, "zero_hit_terms": [], "corpus_non_ws_chars": 0}
    lexicon_path = bundle_dir / "lexicon.json"
    if lexicon_path.exists():
        lexicon_cfg = load_personal_lexicon(lexicon_path)

    critiques = load_critiques(bundle_dir, scene=scene, limit=12)

    people_sections = _slice_h2_sections(people_txt)
    matched_people: list[tuple[str, str]] = []
    if to.strip():
        needle = to.strip().lower()
        matched_people = [(t, b) for t, b in people_sections if needle in t.lower() or needle in b.lower()]

    proj_sections = _slice_h2_sections(projects_txt)
    matched_projects: list[tuple[str, str]] = []
    if topic.strip():
        terms = [w.lower() for w in re.split(r"[\s,，]+", topic.strip()) if w]
        matched_projects = [
            (t, b)
            for t, b in proj_sections
            if any(term in t.lower() or term in b.lower() for term in terms)
        ]
    elif scene in ("email", "speech", "calendar"):
        matched_projects = proj_sections[:2]

    exemplars = _extract_exemplars_from_card(card_txt, target_register=register, limit=max_exemplars)

    cal_analysis: dict | None = None
    if scene == "calendar" and ics_path is not None:
        events = parse_ics(ics_path)
        cal_analysis = analyze_calendar(events, target_date=date, prefs=prefs)

    scene_guides = {
        "sms": [
            "Keep clauses short (<12 chars on average) and reply in 1-3 direct sentences.",
            "Drop formal letter openers/closers ('您好/顺颂商祺/盼复') and assistant greetings.",
            "Match recipient relationship register from memory/people.md without leaking private notes.",
        ],
        "email": [
            "Put your concrete ask or conclusion in paragraph 1 before background context.",
            "Keep numbers, dates, versions, and URLs 100% verbatim from projects/calendar sources.",
            "Do not leak informal diary markers or blocked internal terms.",
        ],
        "speech": [
            "Lead with the main thesis, then support with concrete numbers or incidents.",
            "Keep every spoken clause under ~28 non-whitespace chars for natural breath cadence.",
            "Replace stacked pre-nominal modifiers and '的…的…' chains with short spoken sentences.",
        ],
        "calendar": [
            "Cite only verified busy blocks, conflicts, and buffered free slots computed from the .ics file.",
            "Respect configured focus_blocks and buffer_minutes when proposing new meeting windows.",
            "Keep reschedule replies concise and ready to send via SMS or email.",
        ],
    }

    lines = [
        f"# Replica Scene Packet (`{scene}`)",
        "",
        f"> Target Register: `{register}` | Filtered Private Blocks: `{stripped_total}` | L1 Caps: `、` <= `{limits['、']}/1k`, `；` <= `{limits['；']}/1k`, `——` <= `{limits['——']}/1k`, `（）` <= `{limits['（）']}/1k`",
        "",
        "## 1. Scene Rules",
        "",
    ]
    for g in scene_guides[scene]:
        lines.append(f"- {g}")
    if privacy_cfg["blocked_terms"] or privacy_cfg["blocked_patterns"]:
        lines.append(
            f"- **Privacy Gate Active**: `{len(privacy_cfg['blocked_terms'])}` blocked terms and `{len(privacy_cfg['blocked_patterns'])}` patterns will hard-fail `replica lint`."
        )
    if lexicon_cfg["active"]:
        lines.append(
            f"- **Personal Lexicon Mask Active**: `{len(lexicon_cfg['zero_hit_terms'])}` zero-hit AI idioms derived from `{lexicon_cfg['corpus_non_ws_chars']}` corpus chars will be flagged by `replica check`."
        )

    lines.extend(["", "## 2. Identity Anchors (Privacy-Filtered)", ""])
    if identity_txt.strip():
        lines.append(identity_txt.strip())
    else:
        lines.append("_No non-private identity anchors found._")

    if to.strip() or matched_people:
        lines.extend(["", f"## 3. Recipient Context ({to or 'matched'})", ""])
        if matched_people:
            for title, body in matched_people:
                lines.append(f"### {title}")
                lines.append(body)
                lines.append("")
        else:
            lines.append(f"_No entry matched `{to}` in `memory/people.md`._")

    if matched_projects:
        lines.extend(["", "## 4. Relevant Project Facts", ""])
        for title, body in matched_projects[:3]:
            lines.append(f"### {title}")
            lines.append(body)
            lines.append("")

    if cal_analysis is not None:
        lines.extend(
            [
                "",
                f"## 5. Calendar Analysis ({cal_analysis['date']} · {cal_analysis['timezone']})",
                "",
                f"- **Work hours**: `{cal_analysis['work_hours'][0]}-{cal_analysis['work_hours'][1]}` | **Buffer**: `{cal_analysis['buffer_minutes']}m`",
                f"- **Scheduled events ({len(cal_analysis['events'])})**:",
            ]
        )
        for ev in cal_analysis["events"]:
            att = f" ({', '.join(ev['attendees'][:3])})" if ev["attendees"] else ""
            lines.append(f"  - `{ev['start']}-{ev['end']}` {ev['summary']}{att}")
        lines.append(f"- **Conflicts ({len(cal_analysis['conflicts'])})**:")
        if cal_analysis["conflicts"]:
            for cf in cal_analysis["conflicts"]:
                lines.append(f"  - `{cf['type']}`: {cf['events'][0]} vs {cf['events'][1]} ({cf['window']})")
        else:
            lines.append("  - None")
        lines.append(f"- **Focus-block overlaps ({len(cal_analysis['focus_violations'])})**:")
        if cal_analysis["focus_violations"]:
            for fv in cal_analysis["focus_violations"]:
                lines.append(f"  - `{fv['focus_block']}` overlapped by {fv['event']} ({fv['window']})")
        else:
            lines.append("  - None")
        lines.append("- **Buffered open slots**:")
        if cal_analysis["free_slots"]:
            for slot in cal_analysis["free_slots"]:
                lines.append(f"  - `{slot['start']}-{slot['end']}` ({slot['minutes']}m)")
        else:
            lines.append("  - None")

    if exemplars:
        lines.extend(["", "## 6. Voice Exemplars", ""])
        lines.extend(exemplars)

    if critiques:
        lines.extend(["", "## 7. Author Critique Precedents (Post-Draft Self-Audit)", "", format_critiques_markdown(critiques)])

    lines.extend(
        [
            "",
            "## 8. Post-Draft Verification Command",
            "",
            "```bash",
            f"python3 -m replica check <draft.txt> --bundle {bundle_dir} --scene {scene} --strict",
            "```",
            "",
        ]
    )

    markdown = "\n".join(lines)
    return {
        "scene": scene,
        "register": register,
        "stripped_private_sections": stripped_total,
        "matched_recipient": bool(matched_people),
        "matched_projects": len(matched_projects[:3]),
        "exemplar_count": len(exemplars),
        "critique_count": len(critiques),
        "lexicon_active": lexicon_cfg["active"],
        "calendar_analysis": cal_analysis,
        "markdown": markdown,
    }

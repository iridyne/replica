"""Layer-2 Scene & Audience Compiler with privacy-section stripping (stdlib-only)."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .critique import format_critiques_markdown, load_critiques
from .induce import load_bundle_principles
from .linter import REGISTER_L1_LIMITS, load_personal_lexicon, load_privacy_config
from .media import get_output_scene_spec

VALID_SCENES = ("sms", "email", "outreach", "resume", "speech")
SCENE_TO_REGISTER = {
    "sms": "sms",
    "email": "email",
    "outreach": "email",
    "resume": "email",
    "speech": "speech",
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


def _score_exemplar_head(head: str, *, target_register: str, scene: str) -> int:
    low = head.lower()
    score = 1
    if f"`{target_register}`" in head:
        score += 2
    if scene and (f"`{scene}`" in low or scene in low):
        score += 3
    if "gold" in low or "tier 1" in low:
        score += 1
    return score


def _extract_exemplars_from_card(
    card_text: str,
    *,
    target_register: str,
    scene: str = "",
    limit: int,
) -> list[str]:
    if not card_text or limit <= 0:
        return []
    blocks: list[tuple[int, str]] = []
    cur_head = ""
    cur_body: list[str] = []
    for line in card_text.splitlines():
        if line.startswith("### E"):
            if cur_head and cur_body:
                score = _score_exemplar_head(cur_head, target_register=target_register, scene=scene)
                blocks.append((score, cur_head + "\n" + "\n".join(cur_body).strip()))
            cur_head = line.strip()
            cur_body = []
        elif line.startswith("## ") and cur_head:
            score = _score_exemplar_head(cur_head, target_register=target_register, scene=scene)
            blocks.append((score, cur_head + "\n" + "\n".join(cur_body).strip()))
            cur_head = ""
            cur_body = []
        elif cur_head and line.strip():
            cur_body.append(line)
    if cur_head and cur_body:
        score = _score_exemplar_head(cur_head, target_register=target_register, scene=scene)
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
    allow_private: bool = False,
    max_exemplars: int = 3,
    compact: bool = False,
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
    elif scene in ("email", "outreach", "resume", "speech"):
        matched_projects = proj_sections[:2]

    scene_spec = get_output_scene_spec(scene)
    allowed_tiers = set(scene_spec["allowed_exemplar_tiers"])
    raw_exemplars = _extract_exemplars_from_card(
        card_txt,
        target_register=register,
        scene=scene,
        limit=max_exemplars * 2,
    )
    exemplars: list[str] = []
    for block in raw_exemplars:
        m_tier = re.search(r"Tier\s+(\d)", block.splitlines()[0]) if block.splitlines() else None
        if m_tier and int(m_tier.group(1)) not in allowed_tiers:
            continue
        if not m_tier and scene_spec["casualness"] <= 0.35 and "(`notes`" in block.splitlines()[0]:
            continue
        exemplars.append(block)
        if len(exemplars) >= max_exemplars:
            break

    scene_guides = {
        "sms": [
            "Keep clauses short (<12 chars on average) and reply in 1-3 direct sentences.",
            "Drop formal letter openers/closers ('您好/顺颂商祺/盼复') and assistant greetings.",
            "Match recipient relationship register from memory/people.md without leaking private notes.",
        ],
        "email": [
            "Put your concrete ask or conclusion in paragraph 1 before background context.",
            "Keep numbers, dates, versions, and URLs 100% verbatim from project sources.",
            "Do not leak informal diary markers or blocked internal terms.",
        ],
        "outreach": [
            "Low-casualness peer pitch (casualness=0.30): skip sycophancy, lead with concrete verifiable fit.",
            "External Anchor Rule: every technical claim must bind to a public PR/URL, known employer, or measurable metric; zero self-coined jargon.",
            "Phone-readable length: keep concise and end with one honest, concrete question.",
        ],
        "resume": [
            "Strict formal engineering specification (casualness=0.10): zero colloquialisms, zero hype adjectives.",
            "Every bullet follows: concrete failure/problem -> deterministic mechanism -> attributable verified outcome.",
            "Reject any unanchored private project, unlanded prototype, or unverified claim.",
        ],
        "speech": [
            "Lead with the main thesis, then support with concrete numbers or incidents.",
            "Keep every spoken clause under ~28 non-whitespace chars for natural breath cadence.",
            "Replace stacked pre-nominal modifiers and '的…的…' chains with short spoken sentences.",
        ],
    }

    if compact:
        lines = [
            f"# Replica Compact Packet (`{scene}` | reg=`{register}` | casualness=`{scene_spec['casualness']}` | tiers=`{sorted(allowed_tiers)}` | caps: `、`≤{limits['、']} `；`≤{limits['；']} `——`≤{limits['——']} `（）`≤{limits['（）']})",
            "LAYER0_FLOOR: 80% ASD-STE100 (short clauses, active voice, 1 point/clause, keep essential qualifiers) + zero ZH calques ('API 契约/差异评论/底稿/卡点') or dangling '针对…' clauses.",
        ]
        if privacy_cfg["blocked_terms"] or privacy_cfg["blocked_patterns"]:
            lines.append(
                f"PRIVACY_GATE: active ({len(privacy_cfg['blocked_terms'])} terms, {len(privacy_cfg['blocked_patterns'])} patterns)"
            )
        if lexicon_cfg["active"]:
            lines.append(f"LEXICON_MASK: active ({len(lexicon_cfg['zero_hit_terms'])} zero-hit terms)")
        if identity_txt.strip():
            lines.extend(["", "## Identity", identity_txt.strip()])
        if matched_people:
            lines.append("")
            lines.append("## Recipient")
            for title, body in matched_people:
                lines.append(f"### {title}\n{body}")
        if matched_projects:
            lines.append("")
            lines.append("## Facts")
            for title, body in matched_projects[:2]:
                lines.append(f"### {title}\n{body}")
        if exemplars:
            lines.extend(["", "## Exemplars", *exemplars])
        if critiques:
            lines.extend(["", "## Critiques", format_critiques_markdown(critiques)])
        norm_p = load_bundle_principles(bundle_dir)
        if norm_p and norm_p.get("principles"):
            p_lines = [f"- {r['statement']}" for r in norm_p["principles"]]
            lines.extend(["", "## Normative Principles", *p_lines])
        markdown = "\n".join(lines).strip() + "\n"
        return {
            "scene": scene,
            "register": register,
            "casualness": scene_spec["casualness"],
            "allowed_exemplar_tiers": sorted(allowed_tiers),
            "compact": True,
            "stripped_private_sections": stripped_total,
            "matched_recipient": bool(matched_people),
            "matched_projects": len(matched_projects[:2]),
            "exemplar_count": len(exemplars),
            "critique_count": len(critiques),
            "lexicon_active": lexicon_cfg["active"],
            "markdown": markdown,
        }

    lines = [
        f"# Replica Scene Packet (`{scene}`)",
        "",
        f"> Target Register: `{register}` | Casualness: `{scene_spec['casualness']}` | Allowed Exemplar Tiers: `{sorted(allowed_tiers)}` | Filtered Private Blocks: `{stripped_total}` | L1 Caps: `、` <= `{limits['、']}/1k`, `；` <= `{limits['；']}/1k`, `——` <= `{limits['——']}/1k`, `（）` <= `{limits['（）']}/1k`",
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

    lines.extend(
        [
            "",
            "## 1b. Layer 0 Readability Floor (80% ASD-STE100 + Anti-Calque)",
            "",
            "- **80% STE Structural Core**: Keep clauses short (`<=20` EN words / `<=25` ZH chars), 1 point per clause, active voice (`who + concrete verb + object`), 1 term = 1 meaning, condition before action (`如果/当…，再…`), and zero hollow light verbs (`进行了优化` / `performed an optimization of`).",
            "- **20% Domain Flexibility**: Keep standard technical identifiers (`PostToolUse`, `cgroup`, `MCP`) and honest epistemic/statistical qualifiers (`假说`, `约 91%`, `~`, `FP`) intact.",
            "- **Zero Chinese Grammar Defects or Calques**: Close every `针对…` / `排查出…` clause with an explicit noun head (`…的问题 / …的原因`); ensure valid subject-verb pairs (a proposal document cannot `试运行`); keep coordinate objects symmetric; ban literal English calques (`API 契约`, `差异评论`, `交卷契约`, `证据底稿`, `人工确认卡点`).",
            "- **No Self-Sabotaging Disclaimers**: Never open READMEs or pitches with neurotic disclaimers (`明确边界：规则判断不了…`).",
        ]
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

    if exemplars:
        lines.extend(["", "## 5. Voice Exemplars", ""])
        lines.extend(exemplars)

    if critiques:
        lines.extend(["", "## 6. Author Critique Precedents (Post-Draft Self-Audit)", "", format_critiques_markdown(critiques)])

    norm_p = load_bundle_principles(bundle_dir)
    if norm_p and norm_p.get("principles"):
        lines.extend(["", "## 6b. Induced Normative Quality Principles", ""])
        for r in norm_p["principles"]:
            lines.append(f"- **`{r['id']}`**: {r['statement']}")

    lines.extend(
        [
            "",
            "## 7. Post-Draft Verification Command",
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
        "casualness": scene_spec["casualness"],
        "allowed_exemplar_tiers": sorted(allowed_tiers),
        "stripped_private_sections": stripped_total,
        "matched_recipient": bool(matched_people),
        "matched_projects": len(matched_projects[:3]),
        "exemplar_count": len(exemplars),
        "critique_count": len(critiques),
        "lexicon_active": lexicon_cfg["active"],
        "markdown": markdown,
    }

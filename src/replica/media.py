"""Input-medium signal reliability weights and output-scene casualness specifications (stdlib-only).

Encodes two orthogonal first-principles matrices:
1. Input Medium Trust Matrix: not all personal text carries equal stylistic authority.
   Carefully edited outbound prose (weight 1.0) governs cadence and exemplars; informal notes
   (weight 0.45) govern zero-hit lexicon and logical connectors; voice-dictated agent sessions
   (weight 0.25, discounted when ASR fillers appear) carry critique *intent* only and never L1 cadence.
2. Output Scene Casualness Spectrum: from formal resume/docs (casualness 0.10) to outreach (0.30),
   work email (0.40), speech (0.60), and IM/chat (0.85), gating which input tiers may supply exemplars.
"""

from __future__ import annotations

import re
from typing import Any

INPUT_MEDIUM_PROFILES: dict[str, dict[str, Any]] = {
    "curated_outbound": {
        "tier": 1,
        "trust_weight": 1.00,
        "allow_exemplars": True,
        "allow_l1_cadence": True,
        "allow_lexicon": True,
        "allow_critique_intent": True,
        "description": "Human-finalized emails (.eml), verified draft->final pairs, or curated outbound prose.",
    },
    "deliberate_prose": {
        "tier": 2,
        "trust_weight": 0.80,
        "allow_exemplars": True,
        "allow_l1_cadence": True,
        "allow_lexicon": True,
        "allow_critique_intent": True,
        "description": "Deliberately written Markdown/text articles, technical docs, or long-form posts.",
    },
    "informal_chat": {
        "tier": 3,
        "trust_weight": 0.55,
        "allow_exemplars": False,  # Allowed for sms/speech scenes only; quarantined from formal outreach/resume
        "allow_l1_cadence": False,  # Valid for sms register only, not formal email/resume
        "allow_lexicon": True,
        "allow_critique_intent": True,
        "description": "Direct IM / Telegram / WeChat chat export JSON messages (author-filtered).",
    },
    "informal_notes": {
        "tier": 3,
        "trust_weight": 0.45,
        "allow_exemplars": False,  # Restricted to notes/chat scenes; quarantined from formal outreach/resume
        "allow_l1_cadence": False,  # Valid for notes register only, not formal email/resume
        "allow_lexicon": True,
        "allow_critique_intent": True,
        "description": "Quick personal memos (Flomo/Notion HTML exports, stream-of-consciousness diary notes).",
    },
    "agent_session": {
        "tier": 4,
        "trust_weight": 0.25,
        "asr_discounted_weight": 0.15,
        "allow_exemplars": False,
        "allow_l1_cadence": False,
        "allow_lexicon": False,  # Voice/ASR typos and coding commands must not pollute lexical baselines
        "allow_critique_intent": True,
        "description": "Coding-agent chat traces (Claude Code / Codex / OMP); extract explicit critique intent only.",
    },
}

OUTPUT_SCENE_SPECS: dict[str, dict[str, Any]] = {
    "resume": {
        "casualness": 0.10,
        "register": "email",
        "plain_text": True,
        "allowed_exemplar_tiers": (1, 2),
        "strict_unanchored_gate": True,
        "description": "High-stakes resume bullets: zero colloquialisms, maximum verifiable anchor density.",
    },
    "outreach": {
        "casualness": 0.30,
        "register": "email",
        "plain_text": True,
        "allowed_exemplar_tiers": (1, 2),
        "strict_unanchored_gate": True,
        "description": "Job applications, cold outreach, and peer technical pitches: calm, anchored, zero boasts.",
    },
    "email": {
        "casualness": 0.40,
        "register": "email",
        "plain_text": True,
        "allowed_exemplar_tiers": (1, 2),
        "strict_unanchored_gate": False,
        "description": "Day-to-day work emails and async project updates.",
    },
    "general": {
        "casualness": 0.50,
        "register": "general",
        "plain_text": False,
        "allowed_exemplar_tiers": (1, 2),
        "strict_unanchored_gate": False,
        "description": "General technical writing, RFCs, READMEs, and blog posts.",
    },
    "speech": {
        "casualness": 0.60,
        "register": "speech",
        "plain_text": False,
        "allowed_exemplar_tiers": (1, 2, 3),
        "strict_unanchored_gate": False,
        "description": "Spoken talk outlines and video scripts (short breath clauses <= 28 units).",
    },
    "sms": {
        "casualness": 0.85,
        "register": "sms",
        "plain_text": True,
        "allowed_exemplar_tiers": (1, 2, 3),
        "strict_unanchored_gate": False,
        "description": "Direct IM / WeChat / Slack chat: relaxed, brief, zero formal letter wrappers.",
    },
    "notes": {
        "casualness": 0.90,
        "register": "notes",
        "plain_text": False,
        "allowed_exemplar_tiers": (1, 2, 3),
        "strict_unanchored_gate": False,
        "description": "Private thinking notes and informal reflections.",
    },
}

# Spoken / voice-dictation ASR disfluency markers common in dictated agent prompts
_ASR_FILLER_RE = re.compile(
    r"(?:就是说|然后的话|然后就是|那个啥|怎么说呢|的话[，,、]|"
    r"(?:这个|那个)\s*(?:这个|那个)|"
    r"[，,\s](?:呃|嗯|啊)[，,\s]|"
    r"你这边|我这边|"
    r"(?:这个|那个)[\u4e00-\u9fff]{1,4}的(?:这个|那个)|"
    r"\b(?:uh|um|you know|like,\s+like)\b)",
    re.IGNORECASE,
)


def detect_asr_spoken_noise(text: str) -> dict[str, Any]:
    """Detect voice-dictation / spoken disfluency markers to downweight raw session reliability."""
    hits = _ASR_FILLER_RE.findall(text)
    nws = max(1, len(re.sub(r"\s+", "", text)))
    density_per_100 = round(len(hits) * 100.0 / nws, 2)
    is_noisy = len(hits) >= 2 or density_per_100 >= 2.0
    return {
        "voice_asr_detected": is_noisy,
        "filler_hits": len(hits),
        "density_per_100c": density_per_100,
    }


def infer_input_medium(source_name: str, register: str) -> str:
    """Classify an input corpus file into its reliability medium tier."""
    low = source_name.lower()
    if low.endswith((".eml", ".mbox")) or "final." in low:
        return "curated_outbound"
    if low.endswith(".json") or register == "sms":
        return "informal_chat"
    if low.endswith((".html", ".htm")) or "flomo" in low or register == "notes":
        return "informal_notes"
    if low.endswith(".jsonl") and ("session" in low or "claude" in low or "codex" in low):
        return "agent_session"
    if register == "email":
        return "curated_outbound"
    return "deliberate_prose"


def get_output_scene_spec(scene: str) -> dict[str, Any]:
    """Return casualness and allowed input-tier policy for a target output scene."""
    return dict(OUTPUT_SCENE_SPECS.get(scene, OUTPUT_SCENE_SPECS["general"]))

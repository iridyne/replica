# Replica

[简体中文](README.md) | English

[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Compatible-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**Zero-dependency personal Language Normative Mask compiler & outbound gate: a from-zero methodology and stdlib CLI that lets anyone compile their own corpus and real edits into a personal AI writing mask, privacy gate, and critique precedent critic.**

> This repository ships **pure methodology, generic tooling, and synthetic fixtures only**—zero pre-baked personal corpus, zero private critiques, and zero PII. Every user compiles their own local `.replica/` mask from scratch.

---

## One-Line Prompt or One CLI Command to Start

### Option A: Paste One Line into Claude Code / Codex / Cursor (Zero CLI Memorization)

```bash
npx skills add https://github.com/iridyne/replica
```

Or ask your coding agent directly:

```text
Install this skill for me: https://github.com/iridyne/replica
```

Then run daily tasks with a single sentence:

```text
Build a .replica bundle from ./my-notes using replica
Reply to Alex's text in my voice: free after 15:00 today, no formal greetings
Read examples/demo_calendar.ics, list today's conflicts, and draft an email reschedule without altering metrics
Learn my editing habits from ./my-edits pairs and suggest replica.toml rules
```

### Option B: One CLI Command in 10 Seconds (Python `>=3.12`, Stdlib-Only)

```bash
# 1. Zero-side-effect 4-layer walkthrough (bundle -> calendar/sms pack -> privacy lint -> diff learn)
git clone https://github.com/iridyne/replica.git && cd replica && PYTHONPATH=src python3 -m replica demo

# 2. One-command onboarding from your own writing folder into a .replica/ bundle
PYTHONPATH=src python3 -m replica quickstart ./my-notes --out .replica
```

---

## 10-Second Comparison: Rescheduling Thursday + Sending a Project Update

| Approach | Sample Output | Why It Differs |
|---|---|---|
| **Raw LLM** | *"Hope this helps! We continue empowering closed-loop synergy... Happy to chat anytime tomorrow!"* | Generic AI filler, ignores that Alex is a close peer, and invents wide-open availability. |
| **Generic Humanizer** | *"I updated the build script recently; let me know if tomorrow works to sync."* | Removes cliché buzzwords, yet loses `40m -> 6m` metrics and your calendar constraints unless re-prompted every turn. |
| **Replica Personal Bundle** | *"Alex, 10am clashes tomorrow; I'm open after 15:00. Manifest checks cut cold-build debugging from 40m to 6m—want to sync at 15:30?"* | `pack` pulls recipient register, project facts, and `.ics` free slots while stripping private blocks; `lint` + `verify-edit` block leaks and numeric drift before sending. |

---

## Four Daily Scenes + Diff Learning

| Scene | 1-Line Agent Prompt | Exact Reproducible CLI Command |
|---|---|---|
| **SMS / IM (`sms`)** | `Reply to Alex in my casual text voice` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene sms --to Alex` |
| **Email (`email`)** | `Draft an upfront project update email` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene email --topic Cache` |
| **Speech (`speech`)** | `Write a crisp spoken talk outline on CLI testing` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene speech --topic CLI` |
| **Calendar (`calendar`)** | `Find conflicts and free buffered slots in my .ics` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene calendar --ics examples/demo_calendar.ics` |
| **Auto-Learn (`learn`)** | `Extract phrases I keep deleting into replica.toml` | `PYTHONPATH=src python3 -m replica learn --from-pairs examples/demo_pairs` |

Gate any candidate draft (auto-discovers `.replica/` upward from CWD, supports inline/stdin zero-temp-file `check` for AI agents):

```bash
# Atomic agent check via stdin (lint + auto privacy gate + optional --before-text parity, zero temp files)
printf "Free after 15:00 today, want to sync at 15:30?" | PYTHONPATH=src python3 -m replica check --scene sms --strict --json --stdin

# Or lint an explicit draft file with custom config
PYTHONPATH=src python3 -m replica lint draft.txt --config examples/demo_replica/replica.toml --register sms --plain-text --strict
```

Run the pinned pre-2022 Chinese real-prose & multi-register benchmark (`9` unmodified MIT/Apache docs + `15` curated baselines: `0.0%` structural FP, `100.0%` recall across `16` AI-slop/leak probes & `6` fact-gate pairs):

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## Four-Layer Architecture (`.replica/` Bundle)

```mermaid
flowchart TD
    A["Past Prose + Human Edits"] --> B["Layer 1: Personal Kernel (.replica/)<br/>quickstart / init --bundle"]
    B --> C["Layer 2: Scene & Audience Compiler (replica pack)<br/>Strip private tiers + Match people/projects/.ics slots"]
    C --> D["Host Agent Draft<br/>Only minimal floor + scene-matched exemplars"]
    D --> E["Layer 3: Zero-LLM Outbound Gate<br/>replica lint (--config + privacy.toml) & verify-edit"]
    E -- "Leak / Slop / Metric Drift" --> D
    E -- "Approved" --> F["Ready-to-Send Output"]
    F --> G["Layer 4: Zero-Friction Learner (replica learn)<br/>Scan edit pairs / git commits / JSONL ledger"]
```

Everything inside `.replica/` stays plain-text Markdown and TOML:

- `identity.md` (`public` / `work` / `private` section markers)
- `voice-card.md` + `replica.toml` (L1 baselines, non-overlapping MMR exemplars, 5 registers: `general`, `notes`, `email`, `sms`, `speech`)
- `lexicon.json` (privacy-safe aggregate counts flagging foreign AI mannered idioms that appear 0 times in your own corpus)
- `critiques.jsonl` (your personal `substance` / `structure` / `voice` critique precedents powering isolated cold-critic reviews via `replica critique`)
- `privacy.toml` (`blocked_terms` and `blocked_patterns` hard-fail outbound lint with redacted logs)
- `memory/` (`projects.md`, `people.md`, `prefs.toml` work hours, buffer minutes, and focus blocks)

---

## Honest Boundaries & Privacy Guarantee

- **Zero AI-Detector Evasion**: Replica never targets probabilistic detectors or synonym-spinning. Every rule enforces factual/numeric conservation, register clarity, and strict outbound privacy.
- **No Diary Bleed**: `pack` defaults to stripping `private` sections unless `--allow-private` is explicitly passed, and `init` warns when informal notes dominate an `email` target corpus.
- **Zero Personal Data Checked In**: `raw-corpus/`, `private/`, `.replica/`, and `*.jsonl` are ignored by `.gitignore`; all `examples/` files are synthetic.

---

## Documentation Index

| Document | Scope |
|---|---|
| [`docs/product-thesis.md`](docs/product-thesis.md) | **Product Thesis & Dual-Pillar Keynote**: De-AI / Anti-Slop (subtractive gate) × Personal Fidelity & Distillation (additive kernel) |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | **From-Zero Language Normative Mask Methodology**: 3 Golden De-AI Methods, register de-confounding, and Dual-Brain Personal Critic (`lexicon.json` + `critiques.jsonl`) |
| [`benchmarks/README.md`](benchmarks/README.md) | Pre-2022 MIT/Apache Chinese real-prose + multi-register benchmark (`49` SHA-256 pinned fixtures) |
| [`docs/research/second-identity-instantiation.md`](docs/research/second-identity-instantiation.md) | 4-layer personal replica spec unifying OSS persona tools, `SOUL.md`, and deterministic gating |
| [`ROADMAP.md`](ROADMAP.md) | Target scope, core innovations, and M0–M4 milestones |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | `agentskills.io`-compliant workflow with 1-line triggers |
| [`docs/research/architecture.md`](docs/research/architecture.md) | Two-stage generation/gating architecture and sealed holdout design |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Audit of 13 anti-slop repos (`E01–E11`, counter-examples `CE01–CE08`) |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code & issue analysis of 6 voice distillation repositories |
| [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md) | Chinese de-AI synthesis and Track B rule calibration |
| [`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) | Primary-source notes on GKD, Distilling Step-by-Step, and 2025–2026 papers |

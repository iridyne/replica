# Replica

[简体中文](README.md) | English

[![CI](https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg)](https://github.com/iridyne/replica/actions/workflows/ci.yml)
[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**Feed your own notes and past emails to your AI Agent. Make Claude Code, Codex, Cursor (or any BYOK model) write in your real voice—stripping AI slop while preserving every number, URL, relationship, and calendar slot.**

> Zero third-party dependencies (pure Python 3.12+ stdlib), built **Agent-first** for coding-agent harnesses. This repository ships methodology, deterministic gates, synthetic fixtures, and pinned open benchmarks only—zero pre-baked personal data or secrets. Every user compiles and owns their local `.replica/` voice library from scratch.

---

## 10-Second Diff: Rescheduling Thursday + Sending a Project Update

| Approach | Sample Output | What Goes Wrong |
|---|---|---|
| **Raw LLM** | *"Hope this helps! We continue empowering closed-loop synergy... Happy to chat anytime tomorrow!"* | Stuffed with AI filler, ignores that Alex is a close peer, and invents wide-open availability. |
| **Generic Anti-Slop Prompt** | *"I updated the build script recently; let me know if tomorrow works to sync."* | Scrubs cliché phrasing, yet wipes out your `40m -> 6m` metric and calendar constraints. |
| **Replica + Your Agent** | *"Alex, 10am clashes tomorrow; I'm open after 15:00. Manifest checks cut cold-build debugging from 40m to 6m—want to sync at 15:30?"* | Your agent packs positive voice exemplars, recipient tone, verified facts, and `.ics` free slots (stripping private blocks), then runs a zero-LLM gate before showing output. |

---

## 30-Second Setup for Your AI Agent (Primary Mode: Claude Code / Codex / Cursor)

No CLI flags to memorize—install the skill once and let your agent run the full loop automatically.

### 1. Install (Pick Any)

**Zero-terminal: paste directly into Claude Code / Codex / Cursor**

```text
Install this skill for me: https://github.com/iridyne/replica
```

**Or one command across AgentSkills-compatible runtimes**

```bash
npx skills add https://github.com/iridyne/replica
```

**Or native Claude Code plugin marketplace**

```text
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

### 2. Point Your Agent at Your Writing Folder and Talk Normally

Drop your past prose into a folder (supports `.md`, `.txt`, Flomo/Notion `.html`, exported `.eml` emails, and `.jsonl`), then prompt your agent in plain language:

| Tell Your Agent | What Replica Runs Automatically |
|---|---|
| `Build my .replica voice library from ./my-notes using replica` | `quickstart` extracts your cadence baselines, MMR-deduped voice exemplars, personal zero-hit AI jargon index (`lexicon.json`), and memory templates |
| `Reply to Alex's text in my voice: free after 15:00, no formal greetings` | `pack --scene sms` → agent drafts → `check --stdin --strict --json` gates slop, privacy, and register before replying |
| `Check schedule.ics and write Alex a reschedule email in my voice` | Computes free buffered slots + matches project facts → strips `private` blocks → enforces `verify-edit` numeric/URL parity |
| `Learn what AI phrases I keep deleting from ./my-edits` | `learn --from-pairs` (or `--from-git`) mines your real human edits into reviewable `replica.toml` rules |

---

## Pinned Real-Prose Benchmark (`55` SHA-256 Fixtures, Verified on Every CI Run)

Backed by [`benchmarks/`](benchmarks/README.md) (`9` unmodified pre-2022 MIT/Apache Chinese open-source engineering docs + `15` curated register fixtures + `25` AI-slop/privacy probes + `6` edit-parity pairs):

- **Human Clean Structural FP**: **`0.0%`** (`0/24`, CI gate `<= 5.0%`)
- **AI-Slop & Privacy Leak Recall**: **`100.0%`** (`25/25`, including bilingual sentence-unit calibration & 17 structural rules)
- **Edit Parity Fact Gate**: **`100.0%`** (`6/6`)

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## Two-Stage Architecture (Additive Voice Kernel × Subtractive Deterministic Gate)

```mermaid
flowchart TD
    A["Your Corpus (.md/.txt/.html/.eml/.jsonl)"] --> B["Layer 1: Local Plain-Text Voice Library (.replica/)<br/>voice-card · replica.toml · lexicon.json · privacy.toml"]
    B --> C["Layer 2: Scene Compiler (pack)<br/>Slice sms/email/speech/calendar + Strip private blocks"]
    C --> D["Your AI Agent / BYOK LLM Drafts<br/>(Stage 1 sees positive exemplars only — no banned-word pollution)"]
    D --> E["Layer 3: Zero-LLM Deterministic Gate (check)<br/>Anti-slop + Personal lexicon + Privacy fail-closed + Numeric/URL parity"]
    E -- "Flagged -> Targeted surgical repair" --> D
    E -- "Clean" --> F["Ready-to-Send Output"]
    F --> G["Layer 4: Diff Learner & Precedents (learn / critique)<br/>Continuously align from pairs / git diff / critiques.jsonl"]
```

---

## Secondary Mode: Standalone BYOK CLI (Headless Scripts / No Coding Agent)

Need to run your `.replica/` voice library directly from scripts or a terminal with your own API key? Replica ships zero-dependency `replica draft` and `replica rewrite` supporting OpenAI-compatible APIs (OpenAI, DeepSeek, OpenRouter, Ollama/vLLM) and Anthropic Messages API with automatic gate-driven surgical repair:

```bash
# 10-second zero-side-effect demo (no API key required)
git clone https://github.com/iridyne/replica.git && cd replica
PYTHONPATH=src python3 -m replica demo

# Inspect compiled Stage-1 prompt offline without spending a token
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "Sync tomorrow at 15:30"

# Run with your own BYOK key (OPENAI_API_KEY / DEEPSEEK_API_KEY / OPENROUTER_API_KEY / ANTHROPIC_API_KEY)
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "Tell Alex I'm free after 15:00 and cold builds dropped from 40m to 6m"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt

# Local Ollama / vLLM (no key needed; bypasses local system HTTP proxies)
PYTHONPATH=src python3 -m replica draft --base-url http://localhost:11434/v1 --model qwen2.5:14b --scene sms --to Alex "Does 15:30 work tomorrow?"
```

Optional defaults can live in `.replica/llm.toml` (stores only `api_key_env` var names; refuses plaintext `api_key` fail-closed).

---

## Honest Boundaries & Privacy Guarantee

- **Zero AI-Detector Evasion**: Never targets probabilistic detectors or synonym-spinning; enforces factual/numeric conservation, register clarity, and strict outbound privacy.
- **No Diary Bleed**: `pack` strips `<!-- visibility: private -->` and `<!-- private:start -->...<!-- private:end -->` by default; `privacy.toml` matches fail closed and withhold leaked drafts.
- **Zero Personal Data Checked In**: `.replica/`, `raw-corpus/`, `private/`, and `*.jsonl` are gitignored; all `examples/` files are synthetic.

---

## Documentation Index

| Document | Scope |
|---|---|
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | `agentskills.io`-compliant Agent Skill trigger specification |
| [`benchmarks/README.md`](benchmarks/README.md) | Pre-2022 MIT/Apache Chinese real-prose & multi-register benchmark (`55` SHA-256 fixtures) |
| [`docs/product-thesis.md`](docs/product-thesis.md) | Dual-pillar thesis: De-AI / Anti-Slop (subtractive gate) × Personal Distillation (additive kernel) |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | Language Normative Mask methodology & Dual-Brain Personal Critic |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Code teardown of `13` anti-slop repos (`E01–E11`, counter-examples `CE01–CE08`) |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code & issue audit of `6` voice distillation repos |
| [`ROADMAP.md`](ROADMAP.md) | Five core innovations and M0–M4 roadmap |

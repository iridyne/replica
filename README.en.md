# Replica

[简体中文](README.md) | English

[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![BYOK Ready](https://img.shields.io/badge/LLM-BYOK%20OpenAI%20%7C%20Anthropic%20%7C%20Ollama-111827?style=flat-square)](#3-step-quickstart-collect-corpus--compile-voice-library--byok-output)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Compatible-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**Open-source, zero-dependency personal voice library compiler, BYOK LLM voice runner, and deterministic anti-AI-slop gate: drop in your own notes, emails, or docs to compile a local `.replica/` voice library in seconds, then drive your own BYOK model (OpenAI, DeepSeek, OpenRouter, Anthropic, Ollama — or Claude Code / Codex / Cursor) to draft and rewrite in your exact tone with automatic deterministic gating and surgical repair.**

> This repository ships **pure methodology, zero-dependency compiler & BYOK runner, synthetic fixtures, and pinned open benchmarks only**—zero pre-baked personal corpus, zero private critiques, and zero PII. Every user builds and owns their `.replica/` voice library locally from scratch.

---

## 3-Step Quickstart: Collect Corpus → Compile Voice Library → BYOK Output

Requires Python `3.12+` with **zero third-party `pip` dependencies**:

### Step 1: Collect Your Own Writing Corpus

Place your real writing into a local folder (e.g., `./my-notes`). Supported natively:
- `.md` / `.txt` (Obsidian vaults, blogs, status updates, emails; strips YAML frontmatter and email headers automatically)
- `.html` / `.htm` (Flomo / Notion note exports, including nested `div.content` blocks)
- `.eml` (raw exported sent emails from Apple Mail / Thunderbird / Gmail)
- `.jsonl` (chat or note exports containing `text` / `final` / `original` fields)

### Step 2: Compile Your `.replica/` Voice Library in One Command

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# Run a 10-second zero-side-effect walkthrough on synthetic fixtures
PYTHONPATH=src python3 -m replica demo

# Compile your own corpus into a full .replica/ voice library (voice-card, replica.toml, lexicon.json, privacy.toml, memory/)
PYTHONPATH=src python3 -m replica quickstart ./my-notes --out .replica
```

### Step 3: Drive Your BYOK LLM in Your Own Voice

#### Option A: Standalone BYOK CLI (`replica draft` / `replica rewrite`)

Zero-dependency stdlib HTTP runner supporting OpenAI-compatible APIs (OpenAI, DeepSeek, OpenRouter, Moonshot, Ollama/vLLM) and Anthropic Messages API. Automatically runs **Stage-1 clean positive generation → Stage-2 deterministic lint / privacy / personal-lexicon / numeric-parity gate → targeted surgical repair retries**:

```bash
# 0. Inspect the exact compiled Stage-1 prompt offline without spending a token
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "Tell Alex I'm free after 15:00 tomorrow and cold-build debugging dropped from 40m to 6m"

# 1. Any OpenAI-compatible BYOK provider (OpenAI / DeepSeek / OpenRouter / Kimi)
export DEEPSEEK_API_KEY="sk-..."   # also supports OPENAI_API_KEY / OPENROUTER_API_KEY / REPLICA_API_KEY
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "Tell Alex I'm free after 15:00 tomorrow and cold-build debugging dropped from 40m to 6m"

# 2. Anthropic Claude BYOK (rewrite existing draft into your cadence while enforcing 100% numeric/URL parity)
export ANTHROPIC_API_KEY="sk-ant-..."
PYTHONPATH=src python3 -m replica rewrite --scene email draft.txt --instruction "Keep it brief and direct"

# 3. Local Ollama / vLLM (no API key required; bypasses system HTTP proxies on localhost)
PYTHONPATH=src python3 -m replica draft --base-url http://localhost:11434/v1 --model qwen2.5:14b --scene sms --to Alex "Ask if 15:30 works tomorrow"
```

You can optionally store defaults in `.replica/llm.toml` (**stores only the env var name `api_key_env`; refuses plaintext `api_key` fail-closed**):

```toml
[llm]
provider = "openai"                      # "openai" (OpenAI/DeepSeek/OpenRouter/Ollama) or "anthropic"
base_url = "https://api.deepseek.com/v1"
model = "deepseek-chat"
api_key_env = "DEEPSEEK_API_KEY"
temperature = 0.4
```

#### Option B: Agent-Native Skill in Claude Code / Codex / Cursor

```bash
npx skills add https://github.com/iridyne/replica
```

Then trigger daily tasks in one sentence using your agent's own configured model:

```text
Build a .replica voice library from ./my-notes using replica
Reply to Alex's text in my voice: free after 15:00 today, no formal greetings
Read examples/demo_calendar.ics, find conflicts, and draft a reschedule email without altering metrics
Learn my editing habits from ./my-edits pairs and suggest replica.toml rules
```

---

## 10-Second Comparison: Rescheduling Thursday + Sending a Project Update

| Approach | Sample Output | Why It Differs |
|---|---|---|
| **Raw LLM** | *"Hope this helps! We continue empowering closed-loop synergy... Happy to chat anytime tomorrow!"* | Generic AI filler, ignores that Alex is a close peer, and invents wide-open availability. |
| **Generic Humanizer** | *"I updated the build script recently; let me know if tomorrow works to sync."* | Removes cliché buzzwords, yet loses `40m -> 6m` metrics and your calendar constraints unless re-prompted every turn. |
| **Replica + BYOK Gate** | *"Alex, 10am clashes tomorrow; I'm open after 15:00. Manifest checks cut cold-build debugging from 40m to 6m—want to sync at 15:30?"* | `pack` pulls recipient register, project facts, and `.ics` free slots while stripping private blocks; Stage-2 deterministic gating + auto-repair blocks leaks, slop, and numeric drift before output. |

---

## Pinned Real-Prose Benchmark (`replica eval`, `55` SHA-256 Fixtures)

Includes [`benchmarks/`](benchmarks/README.md): **`9` unmodified pre-2022 MIT/Apache Chinese open-source engineering docs** + **`15` curated multi-register baselines** + **`25` AI-slop & privacy leak fixtures** + **`6` edit-parity pairs**:

- **Human Clean Structural FP**: **`0.0%`** (`0/24`, gate `<= 5.0%`)
- **Global Uncalibrated Strict FP (incl. L1 punctuation)**: **`16.7%`** (`4/24`, reduced from `25.0%` via small-sample L1 floors)
- **AI-Slop & Privacy Leak Recall**: **`100.0%`** (`25/25`, including bilingual sentence-unit calibration & 17 structural rules)
- **Edit Parity Fact Gate**: **`100.0%`** (`6/6`)

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## Four-Layer Architecture (`.replica/` Bundle)

```mermaid
flowchart TD
    A["Personal Corpus (.md/.txt/.html/.eml/.jsonl) + Edits"] --> B["Layer 1: Voice Library (.replica/)<br/>quickstart / init --bundle"]
    B --> C["Layer 2: Scene & Audience Compiler (replica pack)<br/>Strip private tiers + Match people/projects/.ics slots"]
    C --> D["BYOK LLM / Host Agent Draft<br/>(Stage 1: positive exemplars only, no banned-word pollution)"]
    D --> E["Layer 3: Zero-LLM Outbound Gate<br/>lint + privacy.toml + lexicon.json + verify-edit"]
    E -- "Leak / Slop / Metric Drift -> Surgical Repair Retry" --> D
    E -- "Approved" --> F["Ready-to-Send Output"]
    F --> G["Layer 4: Diff Learner & Precedents (learn / critique)<br/>Scan edit pairs / git commits / critiques.jsonl"]
```

Everything inside `.replica/` stays plain-text Markdown, JSON, and TOML:
- `identity.md` (`public` / `work` / `private` visibility boundaries)
- `voice-card.md` + `replica.toml` (L1 cadence baselines, MMR-deduped voice exemplars, 5 register presets)
- `lexicon.json` (privacy-safe aggregate counts flagging foreign AI mannered idioms with 0 occurrences in your corpus)
- `critiques.jsonl` (`substance` / `structure` / `voice` human critique precedents)
- `privacy.toml` (`blocked_terms` and `blocked_patterns` hard-fail outbound output fail-closed with redacted logs)
- `llm.toml` (optional BYOK endpoint defaults referencing `api_key_env` only—never plaintext secrets)
- `memory/` (`projects.md`, `people.md`, `prefs.toml`)

---

## Honest Boundaries & Privacy Guarantee

- **Zero AI-Detector Evasion**: Replica never targets probabilistic detectors or synonym-spinning. Every rule enforces factual/numeric conservation, register clarity, and strict outbound privacy.
- **No Diary Bleed**: `pack` defaults to stripping `private` sections unless `--allow-private` is explicitly passed, and `init` warns when informal notes dominate an `email` target corpus.
- **Zero Secrets or Personal Data Checked In**: `raw-corpus/`, `private/`, `.replica/`, and `*.jsonl` are ignored by `.gitignore`; `llm.toml` rejects plaintext `api_key`; all `examples/` files are synthetic.

---

## Documentation Index

| Document | Scope |
|---|---|
| [`docs/product-thesis.md`](docs/product-thesis.md) | **Product Thesis & Dual-Pillar Keynote**: De-AI / Anti-Slop (subtractive gate) × Personal Fidelity & Distillation (additive kernel) |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | **From-Zero Language Normative Mask Methodology**: 3 Golden De-AI Methods, register de-confounding, and Dual-Brain Personal Critic (`lexicon.json` + `critiques.jsonl`) |
| [`benchmarks/README.md`](benchmarks/README.md) | Pre-2022 MIT/Apache Chinese real-prose + multi-register benchmark (`55` SHA-256 pinned fixtures) |
| [`docs/research/second-identity-instantiation.md`](docs/research/second-identity-instantiation.md) | 4-layer personal replica spec unifying OSS persona tools, `SOUL.md`, and deterministic gating |
| [`ROADMAP.md`](ROADMAP.md) | Target scope, core innovations, and M0–M4 milestones |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | `agentskills.io`-compliant workflow with 1-line triggers |
| [`docs/research/architecture.md`](docs/research/architecture.md) | Two-stage generation/gating architecture and sealed holdout design |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Audit of 13 anti-slop repos (`E01–E11`, counter-examples `CE01–CE08`) |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code & issue analysis of 6 voice distillation repositories |
| [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md) | Chinese de-AI synthesis and Track B rule calibration |
| [`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) | Primary-source notes on GKD, Distilling Step-by-Step, and 2025–2026 papers |

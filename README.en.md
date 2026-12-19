<p align="center">
  <img src="docs/assets/banner.svg" alt="Replica — Agent-First Personal Voice Library Compiler & Deterministic Outbound Gate" width="100%"/>
</p>

<p align="center">
  <a href="README.md">简体中文</a> · <b>English</b> &nbsp;|&nbsp;
  <a href="https://github.com/iridyne/replica/actions/workflows/ci.yml"><img src="https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square" alt="Zero Dependencies"/></a>
  <a href="skills/replica/SKILL.md"><img src="https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square" alt="AgentSkills"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="MIT"/></a>
</p>

**Compile your past notes and emails into a local voice library so Claude Code, Codex, and Cursor write in your real voice—mechanically blocking AI clichés, dropped metrics, calques, and private terms before anything ships.**

<p align="center">
  <img src="docs/assets/demo-review.gif" alt="Replica real CLI demo: blocking dropped metrics, hollow verbs, and passing clean edits" width="100%"/>
</p>

> Pure Python 3.12+ stdlib with zero runtime dependencies, built **Agent-first**: compile multi-register style slices locally under `.replica/`, enforce a **Layer-0 (`80% ASD-STE100` + Chinese anti-calque/grammar) floor**, and gate outbound drafts via a `<50ms` deterministic CLI and native Claude Code `PostToolUse` hook.
> **CI benchmark**: `0/24` structural false alarms on pre-2022 human docs · `25/25` slop/leak recall · `6/6` edit fact-parity.

---

## 30-Second Setup for Your AI Agent (Primary Mode: Claude Code / Codex / Cursor)

Install once and trigger directly in natural language from your coding agent.

```text
# Zero-terminal: paste directly into Claude Code / Codex / Cursor
Install this skill for me: https://github.com/iridyne/replica
```

```bash
# Or one command across AgentSkills-compatible runtimes
npx skills add https://github.com/iridyne/replica
```

```text
# Or native Claude Code plugin (installs Skill + deterministic PostToolUse privacy/slop Hook)
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

Drop your past prose into a folder (`.md`, `.txt`, Flomo/Notion `.html`, `.eml`/`.mbox` sent mail, Telegram/chat export `.json` with `--author-filter`, `.jsonl`), then prompt naturally:

| Tell Your Agent | What Replica Executes Automatically |
|---|---|
| `Build my .replica voice library from ./my-notes using replica` | `quickstart` compiles L1 cadence, L2 opening/paragraph/closing structure, L3 epistemic calibration & closed-class connector deltas, `lexicon.json`, and an automatic **20% sealed holdout (`holdout.json`)** |
| `Run replica distill to extract my L3 decision & stance delta` | Renders a Delta-Only cognitive distillation prompt (rejecting anything a bare LLM already does) without peeking at the sealed holdout |
| `Reply to Alex's text in my voice: free after 15:00, no formal greetings` | `pack --scene sms` strips private blocks → agent drafts → `check --stdin --review --json` separates required fixes from suggestions |
| `Mine my local Claude Code / Codex sessions for style corrections` | `learn --from-sessions` scans local JSONL traces and converts your real in-chat rejections into `critiques.jsonl` and `replica.toml` patches |
| `Score my outreach draft vs the previous version with replica score` | `score --before-text` quantifies exact Before → After deltas in Personal Log-Odds Surprisal (bits/100c), Signal-to-Fluff Ratio (SFR), and unanchored claims |
| `Run replica status to inspect readiness and blind spots` | `status` runs an inspectable 5-dimension diagnostic rubric (0–100%), Train→Holdout generalization self-test, per-scene readiness matrix (`READY`/`PARTIAL`/`COLD_START`), and lowest-friction next actions |
| `This final hand-edited email sounds like me—save it to .replica` | `ingest --scene outreach --stdin` runs fail-closed privacy + Layer-0/anti-slop quality checks, promotes it as a deduplicated gold exemplar, and updates `lexicon.json` |
| `Audit my revised resume bullets against the previous version` | `normative diff` runs a zero-false-alarm reference-anchored check catching dropped numbers/tech tokens, eroded `proposal/假说` qualifiers, collapsed bullets, or newly injected calques/grammar defects |
| `Run replica arena to blind-test Bare LLM vs Generic Humanizer vs Replica` | Runs 3 arms on holdout tasks, scores objective fact retention, privacy safety, and cadence distance, and writes a shuffled blind ballot with exact binomial sign-test p-values |

For offline blind comparison, give each task the same `outputs` map of arm names to actual drafts, including `replica`. No model is called. Vote with `{"A1":{"pick":"B","send":["A","B"]}}`; `send` lists all drafts accepted unchanged. An empty list rejects all; missing means unrated. For grouped paired counts run `PYTHONPATH=src python3 benchmarks/paired_rules.py benchmarks/normative_matched_20.json`.

---

## When to edit and when to keep the original (Review Mode & Honest Limits)

In cold outreach, resumes, and technical proposals, **two foreign AI buzzwords or one unanchored self-coined phrase** can sink credibility in ten seconds:

<p align="center">
  <img src="docs/assets/diff-anatomy-en.svg" alt="Replica Git Diff & Mathematical Attribution Anatomy" width="100%"/>
</p>

| Text | Finding | Decision |
|---|---|---|
| **Original** | A contrast is flagged | Keep “not disk space but permissions” when it rules out a real cause. |
| **Revision** | A measurement is missing | Restore “6 minutes” rather than replacing it with “faster”. |

`check --review --before original.md revised.md` prints a diff, blocks failed edit checks and known grammar/calque defects, and leaves contextual style decisions to the current agent. `check --strict` still fails on any warning. Standalone drafting no longer retries for ordinary style suggestions. Scores do not establish authorship or approval. [Author preference test: 6/10](docs/research/normative-phase3-human-eval.md).

For existing drafts, `replica rewrite article.md --scene general --minimal --json --out revised.md` asks the configured model for exact local edits, not a replacement document. `replica check article.md --edits plan.json --json` applies a plan offline: `{"edits":[{"line":1,"old":"exact unique span","new":"replacement","reason":"why"}]}`. Inspect `applied`, `retained` and `text`. Ambiguous plans fail; a risky change keeps the whole original line. These guards cannot establish semantic equivalence.

---

## System Architecture & Closed-Loop Design

Replica unifies **Tacit Elicitation (P0) → Stylometric Compilation & Heuristic Scoring (P1) → Decoupled 2-Stage Control Loop (P2) → Holdout Self-Test, Readiness Diagnostics & Flywheel (P3)** inside one zero-dependency stdlib engine (design doc in [`docs/architecture-formal.md`](docs/architecture-formal.md), real failure post-mortems in [`docs/dogfooding-log.md`](docs/dogfooding-log.md), editable D2 source in [`docs/assets/architecture-flow.d2`](docs/assets/architecture-flow.d2)):

<p align="center">
  <img src="docs/assets/architecture-concept.svg" alt="Replica System Architecture and Closed-Loop Diagram" width="100%"/>
</p>

## Why Existing Tools Only Solve Half the Problem (First-Principles Breakdown)

Prompt tweaking alone cannot overcome three structural failure modes:

1. **Information Theory — Prior Collapse, Foreign-Word Surprisal & Unanchored Claims**
   - Vague style adjectives carry near-zero bits against an LLM's RLHF prior; dumping raw diaries leaks spoken fillers into formal outreach; and high-stakes drafts fail on **foreign mannered wording** and **unanchored claims**.
   - **Replica's mathematical fix**:
     - **Dirichlet-smoothed Personal Log-Odds Surprisal (`replica score`)**: scores every candidate term via $\delta(w) = \log_2 \frac{r_{\text{AI}}(w)+\alpha}{r_{\text{author}}(w)+\alpha}$ normalized per 10k chars, quantifying foreign AI idioms in Shannon bits while leaving terms you legitimately use at `0 bits`;
     - **Signal-to-Fluff Ratio (`SFR`) & Unanchored Claim Risk**: measures concrete verifiable anchors (PR refs, URLs, metrics, tech IDs) vs zero-entropy hype and flags coined architecture boasts lacking external calibration;
     - **L1 + L2 + L3 Fingerprinting + 20% Sealed Holdout (`holdout.json`)** paired with `replica distill` Delta filtering.
2. **Control Theory — Open-Loop Prompts Drift; Manual Feedback Loops Die in Week 1**
   - Advisory `SKILL.md` reminders get silently skipped on short turns (`CE07`), long blocklists in drafting prompts cause attention priming (`CE01`), and nobody keeps saving manual `draft.md`/`final.md` folders every week.
   - **Replica's fix**: Decouples positive Stage-1 drafting (with an **`80% ASD-STE100` + Chinese anti-calque/grammar Layer-0 floor**) from zero-LLM Stage-2 gating; ships a native **Claude Code `PostToolUse` Hook ([`hooks/hooks.json`](hooks/hooks.json))** that stays invisible during coding, hard-blocks `privacy.toml` leaks fail-closed (`exit 2`), and flags outbound `.md/.txt/.typ` draft issues automatically; and adds **`replica learn --from-sessions`** to mine real style and grammar rejections directly from Claude Code / Codex JSONL logs at zero workflow friction.
3. **Evaluation Science — The Authenticity Gap (`arXiv:2604.24444`: $r = 0.244$) & Linter Illusion**
   - Human self-judged authenticity correlates weakly ($r = 0.244$) with measured style similarity, and zero regex hits still allow structural AI prose, second-order translationese calques, or silently dropped metrics (`Humanizer-zh#37`).
   - **Replica's fix**: Two-layer verification—**`replica eval`** (`55` real-prose & slop fixtures including `9` unmodified pre-2022 MIT/Apache open-source docs, `0.0%` structural FP), reference-anchored **`replica normative diff`**, PLUS end-to-end 3-arm **`replica arena`** scoring objective fact retention, privacy safety, holdout cadence distance, and shuffled blind ballots with exact sign-test p-values.

---

## Bridging Two Split Tracks: Comparison Against Open-Source Peers

Open-source writing skills split into two incomplete camps: **stateless anti-slop rewriters** (lose your context and frequently drop metrics, `Humanizer-zh#37`) and **persona/DNA distillers** (retain AI writing tells, `writing-dna-skill#3`, and lack outbound guards). Replica unifies both inside one zero-dependency deterministic harness:

| Engineering Capability | Stateless Anti-Slop Skills<br>(`humanizer` / `Humanizer-zh` / `stop-slop` / `shuorenhua`) | Persona & Voice DNA Skills<br>(`nuwa-skill` / `distilly` / `writing-dna-skill`) | **Replica** |
|---|---|---|---|
| **Multi-register personal library & privacy stripping** | No (stateless) | Partial (long Markdown cards, no scene slicing) | **Built-in** (`L1+L2+L3` + Casualness isolation + default `private` stripping) |
| **Deterministic `<50ms` zero-LLM outbound gate** | Mostly LLM self-review | Rarely present | **Built-in** (anti-slop + personal 0-hit lexicon + fail-closed `privacy.toml`) |
| **Strict numeric & URL parity (`verify-edit`)** | Rare | No | **Built-in** (auto-rejects dropped metrics / invented URLs) |
| **Mechanical Agent Harness enforcement (Hook)** | No (advisory prompt only) | No | **Built-in** (Claude Code `PostToolUse` Hook scoped to outbound drafts) |
| **Zero-friction feedback from real agent traces** | No / manual pairs | Manual append | **Built-in** (`learn --from-sessions` for Claude Code & Codex JSONL) |
| **Pre-2022 FP benchmark + 3-arm blind arena** | Partial (`shuorenhua` blind eval; few pre-LLM FP sets) | Partial (`nuwa` holdout; no deterministic linter eval) | **Both built-in** (`55`-fixture `eval` + 3-arm blind `arena`) |

---

## Pre-2022 Real-Prose Benchmark (`replica eval`, `55` Checksummed Fixtures, CI-Verified)

- **Human Clean Structural FP**: **`0.0%`** (`0/24`, CI gate `<= 5.0%`)
- **AI-Slop, Layer-0 Calque & Privacy Leak Recall**: **`100.0%`** (`25/25`, bilingual sentence-unit calibration & 23 structural/Layer-0 rules)
- **Edit Parity Fact Gate**: **`100.0%`** (`6/6`)

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## Secondary Mode: Standalone BYOK CLI (Headless Scripts / No Coding Agent)

Run your `.replica/` library directly from any terminal or cron script using OpenAI-compatible APIs (OpenAI, DeepSeek, OpenRouter, Ollama/vLLM) or Anthropic Messages API with automatic gate-driven surgical repair:

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# 10-second offline walkthrough & dry runs (zero tokens spent)
PYTHONPATH=src python3 -m replica demo
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "Sync tomorrow at 15:30"
PYTHONPATH=src python3 -m replica arena --bundle examples/demo_replica --dry-run

# Run live with your BYOK key (OPENAI_API_KEY / DEEPSEEK_API_KEY / OPENROUTER_API_KEY / ANTHROPIC_API_KEY / local Ollama)
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "Tell Alex I'm free after 15:00 and cold builds dropped from 40m to 6m"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt
PYTHONPATH=src python3 -m replica arena --bundle .replica --out-dir ./arena_run
```

Optional `.replica/llm.toml` stores only `api_key_env` variable names (refuses plaintext `api_key` fail-closed); localhost endpoints (e.g., Ollama) require no key and bypass local HTTP proxies automatically.

---

## Honest Boundaries & Documentation Index

- **No AI-Detector Evasion**: Never targets probabilistic detectors or synonym-spinning.
- **No Diary Bleed**: Strips `private` sections by default; `privacy.toml` fails closed.
- **Explicit Scope Boundaries**: Deterministic gates cover lexical/structural style, numeric/URL parity, and fail-closed privacy; open limitations—heuristic prior table ceiling, anti-Goodhart guards, unpublished live BYOK multi-author `arena` leaderboards, and substance-layer STAR depth beyond voice hygiene—are documented transparently in [`docs/dogfooding-log.md`](docs/dogfooding-log.md) and [`ROADMAP.md`](ROADMAP.md).

| Document | Scope |
|---|---|
| [`docs/dogfooding-log.md`](docs/dogfooding-log.md) | **Real Dogfooding Failure Post-Mortems** (5 production failures → root fixes → honest unsolved boundaries) |
| [`docs/architecture-formal.md`](docs/architecture-formal.md) | **System Design & Architecture Breakdown** (4-pillar closed loop, medium/casualness matrices, reproducible `replica eval` separation) |
| [`ROADMAP.md`](ROADMAP.md) | **Red-Team Gap Roadmap** (60-second System-Under-Test audit + M0–M5 milestones) |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | `agentskills.io`-compliant Agent Skill & Claude Code Hook guide |
| [`benchmarks/README.md`](benchmarks/README.md) | Pre-2022 MIT/Apache Chinese real-prose & multi-register benchmark (`55` checksummed fixtures) |
| [`docs/research/normative-phase3-human-eval.md`](docs/research/normative-phase3-human-eval.md) | **Real 10+10 Human Blind Evaluation & Layer-0 (`80% ASD-STE100` + Anti-Calque) Study** |
| [`docs/product-thesis.md`](docs/product-thesis.md) | Dual-pillar thesis: De-AI / Anti-Slop (subtractive gate) × Personal Distillation (additive kernel) |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | From-Zero Language Normative Mask methodology & Dual-Brain Personal Critic |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Code teardown of `13` anti-slop repos (`E01–E11`, counter-examples `CE01–CE08`) |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code & issue audit of `6` voice distillation repos |

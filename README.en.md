<p align="center">
  <img src="docs/assets/banner.svg" alt="Replica — Outbound Fact Gate & Personal Voice Calibration" width="100%"/>
</p>

<p align="center">
  <a href="README.md">简体中文</a> · <b>English</b> &nbsp;|&nbsp;
  <a href="https://github.com/iridyne/replica/actions/workflows/ci.yml"><img src="https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square" alt="Zero Dependencies"/></a>
  <a href="skills/replica/SKILL.md"><img src="https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square" alt="AgentSkills"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="MIT"/></a>
</p>

**Stop chasing universal "humanizers." Replica is a zero-dependency outbound gate for Claude Code, Codex, and Cursor: zero-config checks catch dropped numbers, altered URLs, and leftover placeholders on every edit—then optional calibration fits tone to your own past writing.**

<p align="center">
  <img src="docs/assets/promo-en.gif" alt="Replica demo: blocking dropped metrics and hollow verbs, passing clean edits" width="100%"/>
</p>

> Pure Python 3.12+ stdlib, local-first, `<50ms` per check.
> **CI benchmark**: `0/24` structural false alarms on human prose (including 9 pre-2022 open-source docs) · `25/25` slop/leak recall · `6/6` edit fact-parity.

---

## Two Clear Jobs

1. **Objective outbound floor (zero config)**
   Compare revisions against originals for dropped numbers, modified/invented URLs, and missing code spans; catch unfilled placeholders (`[TODO]`), leftover assistant wrappers, and leaked citation tags; hard-block `privacy.toml` terms when configured.
2. **Personal voice calibration (optional, you decide what's OK)**
   Compile your own `.md`, `.txt`, `.eml`/`.mbox`, Flomo/Notion `.html`, or chat exports into a local `.replica/` bundle so drafts stay close to how you actually write. **Without a calibrated profile for the current register, Replica does not enforce hardcoded punctuation caps**—it won't pressure you into rewriting normal prose to satisfy someone else's style threshold.

---

## 30-Second Setup

```text
# Paste directly into Claude Code / Codex / Cursor
Install this skill for me: https://github.com/iridyne/replica
```

```bash
# Or install via AgentSkills
npx skills add https://github.com/iridyne/replica
```

```text
# Or native Claude Code plugin (Skill + PostToolUse Hook; active when a .replica/ bundle exists in the workspace)
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

### Start zero-config (no corpus needed)

```bash
# Check a revision against the original for dropped metrics, URLs, placeholders, and known defects
PYTHONPATH=src python3 -m replica check --review --before original.md revised.md

# Review a single snippet without forcing personal punctuation thresholds
PYTHONPATH=src python3 -m replica check --review --text 'The failure is permissions, not disk space.'
```

`--review` blocks privacy leaks, objective defects, known grammar/calque errors, and failed edit parity checks. Contextual style suggestions stay advisory for the current session; pass `--strict` only when you want any warning to exit non-zero.

### Calibrate to your own writing (optional)

Once installed in your coding agent, trigger in plain language:

| Tell Your Agent | What Runs Locally |
|---|---|
| `Build my .replica voice library from ./my-notes using replica` | `quickstart` compiles cadence, paragraph structure, zero-hit lexicon (`lexicon.json`), and a **20% sealed holdout** |
| `Reply to Alex in my voice: free after 15:00` | `pack --scene sms` strips private blocks → draft → `check --stdin --review --json` |
| `Mine my local Claude Code / Codex sessions for style corrections` | `learn --from-sessions` turns your real in-chat rejections into `critiques.jsonl` patches |
| `This hand-edited email sounds like me—save it to .replica` | `ingest --scene outreach --stdin` checks privacy/quality and promotes it to gold exemplars |
| `Audit my revised resume bullets against the original` | `normative diff` flags dropped metrics/tech tokens, eroded qualifiers, or newly introduced calques |
| `Run replica status to see what's calibrated` | 5-dimension readiness report and per-scene coverage |

For surgical offline edits without overwriting the original file, pass `--edits plan.json` (risky lines are kept intact):

```json
{"edits":[{"line":1,"old":"exact unique span","new":"replacement","reason":"why"}]}
```

```bash
PYTHONPATH=src python3 -m replica check article.md --edits plan.json --json
```

---

## Non-goals

- **No universal "de-AI" promise**: What reads as "AI-written" is subjective and drifts with how much LLM output each reader consumes—like hunting for mimics in a crowd, suspicion turns ordinary human phrasing into a false alarm. Replica helps you align to **your own bar**, not everyone else's.
- **No AI-detector evasion or synonym spinning**: Never targets probabilistic detectors.
- **No semantic truth or approval guarantee**: Deterministic rules cover fact parity, privacy, and surface syntax. In a [blind author test](docs/research/normative-phase3-human-eval.md), Replica matched **6 of 10** author choices; you make the final call.
- **No diary bleed**: `pack` strips `<!-- visibility: private -->` and `<!-- private:start -->...<!-- private:end -->` blocks by default; `privacy.toml` fails closed with redacted logs.

---

## Benchmark (`replica eval`)

[`benchmarks/`](benchmarks/README.md) ships 55 checksummed fixtures: 9 unmodified pre-2022 MIT/Apache Chinese engineering docs (Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo), 15 curated register baselines, 25 slop/leak samples, and 6 edit-parity pairs.

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

- Human clean structural FP: `0/24` (`0.0%`, CI gate `<= 5.0%`)
- Slop, grammar/calque & privacy leak recall: `25/25` (`100.0%`)
- Edit fact-parity: `6/6` (`100.0%`)

---

## Standalone BYOK CLI (No Coding Agent)

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# 10-second offline walkthrough (no API key needed)
PYTHONPATH=src python3 -m replica demo

# Bring your own key (OpenAI / DeepSeek / OpenRouter / Anthropic / local Ollama)
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "Free after 15:00; cold builds dropped from 40m to 6m"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt
PYTHONPATH=src python3 -m replica rewrite article.md --scene general --minimal --json --out revised.md
```

Optional `.replica/llm.toml` stores only `api_key_env` names (refuses plaintext `api_key`); local Ollama (`http://localhost:11434/v1`) requires no key.

---

## Evaluation & Documentation

See `examples/arena_tasks.json` and `benchmarks/paired_rules.py` for offline blind comparison and paired rule audits ([270-draft study](docs/research/writing-utility.md)).

| Document | Scope |
|---|---|
| [`docs/dogfooding-log.md`](docs/dogfooding-log.md) | Real dogfooding failures, fixes, and remaining limits |
| [`docs/architecture-formal.md`](docs/architecture-formal.md) | Architecture breakdown, register matrix, and heuristics |
| [`docs/research/normative-phase3-human-eval.md`](docs/research/normative-phase3-human-eval.md) | Blind 10+10 author eval & Layer-0 (`80% ASD-STE100` + anti-calque) study |
| [`docs/research/writing-utility.md`](docs/research/writing-utility.md) | 270-draft revision study and reproduction scripts |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Code teardown of 13 anti-slop repos and counter-examples |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code and issue audit of 6 voice-distillation repos |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | Agent Skill spec and Claude Code `PostToolUse` Hook details |
| [`ROADMAP.md`](ROADMAP.md) | Open gaps and roadmap |

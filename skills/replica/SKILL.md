---
name: replica
description: Agent-native personal voice library compiler (`quickstart`/`ingest`), readiness check (`status`), token-efficient scene packer (`pack --compact`), zero-LLM Layer-0 + outbound gate (`check` / `normative diff`), and zero-friction critique/session learner (`critique`/`learn`). Auto-discovers `.replica/` upward from CWD, strips private blocks, and enforces 80% ASD-STE100 readability, Chinese anti-calque/grammar hygiene, anti-AI-slop, personal lexicon, privacy, and numeric/URL parity.
license: MIT
compatibility: Python 3.12+ with standard library only; works across Claude Code, Codex, Cursor, Antigravity, DeepSeek Harness, and standalone BYOK LLMs (OpenAI/DeepSeek/OpenRouter/Anthropic/Ollama).
metadata:
  author: iridyne
  version: "0.5.0"
---

# Replica: 6-Primitive Agent-Native Voice & Outbound Gate Protocol

Run from **any working directory** without `PYTHONPATH` or temporary files via `scripts/replica_run.py`.
`.replica/` is auto-discovered via `REPLICA_HOME`, walking upward from CWD, or `~/.replica/`.

## The 6 Core Agent Primitives (Use These First)

| Primitive | When the Agent Calls It | Exact Command |
|---|---|---|
| **1. `quickstart`** | User points to a folder/file of writing (`.md/.txt/.html/.eml/.mbox/.json/.jsonl`) to build `.replica/` | `python3 scripts/replica_run.py quickstart <dir> --out .replica [--author-filter "<sender>"]` |
| **2. `status`** | Before first draft or when asked "how well have you learned my voice?" | `python3 scripts/replica_run.py status --json` |
| **3. `pack --compact`** | **Before drafting ANY outbound message** (`outreach` / `resume` / `email` / `sms` / `speech`) | `python3 scripts/replica_run.py pack --scene <scene> --compact [--to <name>] [--topic <kw>]` |
| **4. `check --stdin`** | **Before showing ANY outbound draft to the user** (runs lint + personal lexicon + privacy + optional `verify-edit` + taste score in one call) | `printf '%s' "<draft>" \| python3 scripts/replica_run.py check --scene <scene> --strict --json --stdin [--before-text "<facts>"]` |
| **5. `ingest --stdin`** | User hands you a finalized text they love (*"这封才像我，学进去"*) — enforces fail-closed privacy + Layer-0/anti-slop quality gate before promoting as a gold exemplar & updating `lexicon.json` | `printf '%s' "<gold_text>" \| python3 scripts/replica_run.py ingest --scene <scene> --label "<tag>" --stdin --json` |
| **6. `critique` / `learn`** | User rejects/criticizes a phrase, calque, or grammar defect, OR asks to mine past coding-agent sessions | `python3 scripts/replica_run.py critique add --category voice\|structure\|substance\|taste\|layer0_grammar\|layer0_calque --scene <scene> --reason "<why>" --bad "<span_rejected>"` / `learn --from-sessions ~/.claude/projects --apply` |

---

## Mandatory Agent Reflexes (Zero-Exam Tacit Taste Extraction)

1. **Drafting Loop (`pack --compact` -> Draft -> `check --stdin`)**:
   - Always pull `--compact` context for the exact scene (`resume=0.10`, `outreach=0.30`, `email=0.40`, `speech=0.60`, `sms=0.85`). Never mix Tier-3 notes into `outreach`/`resume`.
   - Pipe your candidate draft directly to `check --stdin --strict --json` (zero `/tmp` files). If `ok` is `false`, patch ONLY the flagged spans once and re-run `check` before replying.
   - If rewriting existing facts, pass `--before-text` (or `--before <path>`) in the same `check` call to guarantee numeric/URL parity.
2. **Reflexive Critique Capture (Silent, Zero Extra Questions)**:
   - Whenever the user rejects a phrase, tone, or narrative choice while reviewing a draft (e.g., *"别用红线"*, *"这句太 AI 了"*, *"查出来问题然后呢？"*), **fix the draft first**, then **automatically record the precedent** via `critique add` without asking the user to fill out a questionnaire.
3. **Instant Gold Promotion (`ingest`)**:
   - Whenever the user shares a final message they hand-edited and approved, immediately promote it with `ingest --scene <scene> --stdin --json` (auto-redacts privacy violations fail-closed and deduplicates idempotently).

---

## Secondary / Headless Commands (When Explicitly Requested)

- **L3 Delta Distillation**: `python3 scripts/replica_run.py distill` (appends transferable `## 4. L3` rules to `voice-card.md` without touching `holdout.json`).
- **Before→After Taste & Reference-Anchored Revision Diff**: `python3 scripts/replica_run.py score --before <old> <new>` / `python3 scripts/replica_run.py normative diff --source <old> --candidate <new>` (zero-false-alarm check for dropped numbers/tech anchors, eroded `假说/proposal` qualifiers, collapsed bullets, or newly injected Layer-0 calques/grammar bugs).
- **Headless BYOK Drafting / Blind Arena**: `draft` / `rewrite` / `arena` (OpenAI / DeepSeek / OpenRouter / Anthropic / Ollama).
- **Benchmark Verification**: `python3 scripts/replica_run.py eval`

---
name: replica
description: Personal voice distillation, plainspoken drafting, and deterministic anti-AI-slop linting. Use when compiling a user's historical corpus into a voice card (`replica init`), drafting prose that preserves the author's tone without AI tells, or checking drafts with `replica lint`, `verify-edit`, and `observe`.
license: MIT
compatibility: Python 3.12+ with standard library only; works across Claude Code, Codex, Cursor, Antigravity, and any Agent Skills compatible runtime.
metadata:
  author: Iridyne
  version: "0.2.0"
---

# Replica: Voice Distillation & Deterministic Anti-Slop Workflow

Replica decouples **Stage-1 generation** from **Stage-2 verification** so drafts sound like a concrete author without sacrificing factual precision or picking up second-order spoken-slang cosplay.

## Stage 0: Compile a Personal Voice Kit (`replica init`)

If the user provides historical writing samples (`.md`, `.txt`, `.html`, `.jsonl`) and has not compiled a kit yet, run:

```bash
python3 -m replica.cli init <corpus_path> --out <kit_dir> --register general
```

Use `--register email` for outreach/professional correspondence or `--register notes` for informal memos. Read the generated `<kit_dir>/voice-card.md` before drafting; keep long negative wordlists out of the generation prompt.

## Stage 1: Draft With `nofluff` + Positive Exemplars

When writing or rewriting prose in the user's voice:

1. **Load only the compiled `voice-card.md`** (its 2 tests, 5 rules, L1 cadence targets, and 3-5 real exemplars).
2. **Apply the Deletion Test and Follow-up Test** to every sentence: drop filler adjectives/transitions that carry no facts, and expand coined abstractions into the concrete failure mode or mechanism they point to.
3. **Avoid second-order slang cosplay**: do not force spoken interjections (`拍脑袋`, `拦住`) onto abstract nouns; use direct verbs and plain technical names.
4. **Preserve numbers, versions, URLs, and code tokens verbatim**.

## Stage 2: Deterministic Gate (`replica lint` + `verify-edit`)

Run zero-LLM checks on every completed draft before handing it to the user:

```bash
python3 -m replica.cli lint <draft_path> --config <kit_dir>/replica.toml --plain-text
python3 -m replica.cli verify-edit <original_path> <edited_path>
```

- Fix all `DEFECT` findings (`unfilled-placeholder`, `chatbot-wrapper`, `plain-markdown-*`) before delivery.
- Review `SUGGESTION` findings (`zh-three-step-pipeline`, `zh-long-pre-modifier`, `zh-unprompted-negation`, `zh-colon-label-opener`, `zh-topic-shell-opener`, `zh-noun-stack-slogan`, L1 punctuation drift) and unpack only the spans that improve clarity without losing voice.
- Never let edits drop numeric/URL parity or introduce `不是…而是…` antitheses (`verify-edit` exits non-zero).

## Stage 3: Log Human Corrections (`replica observe`)

When the user edits a generated draft, optionally record the full pair into a local JSONL ledger to guide future threshold calibration:

```bash
python3 -m replica.cli observe record-original <draft.txt> --ledger private/edits.jsonl --register general
python3 -m replica.cli observe record-final <final.txt> --ledger private/edits.jsonl --id <entry_id> --bucket voice
```

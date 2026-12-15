---
name: replica
display_name: Replica 中文改稿与个人语气校对
display_name_en: Replica Chinese Editing and Personal Voice
description: 中文去 AI 味、润色邮件和周报、按本人语气起草、复查改稿是否丢数字或改承诺。Review or minimally edit Chinese drafts, preserve facts and match the author's voice.
description_zh: 检查邮件、周报和技术稿中的套话，对照原文标出改动，保留数字、链接和必要限定。
description_en: Review emails, updates and technical drafts for filler, changed figures, links and missing qualifications.
examples_zh:
  - 帮我精简这封邮件，保留尚未确认的交付日期，并列出改动理由。
  - 核对这版周报有没有把计划写成已完成。
examples_en:
  - Tighten this email without turning a tentative date into a promise.
version: "0.5.0"
author: iridyne
license: MIT
compatibility: Python 3.12+ standard library, local script execution required.
---

# Replica: 6-Primitive Agent-Native Voice & Outbound Gate Protocol

Run from **any working directory** without `PYTHONPATH` or temporary files via `scripts/replica_run.py`.
`.replica/` is auto-discovered via `REPLICA_HOME`, walking upward from CWD, or `~/.replica/`.

For first use without a personal library, run `python3 scripts/replica_run.py check --review --stdin --json` on the supplied text. Resolve the script relative to this skill, keeping the user's project as the working directory. Do not require imports or access unrelated notes, sessions or mail. Use only materials the user authorizes. Local checks require Python 3.12+ and shell access; the host model sees the text it edits. An external model call needs explicit opt-in and may incur charges.

## The 6 Core Agent Primitives (Use These First)

| Primitive | When the Agent Calls It | Exact Command |
|---|---|---|
| **1. `quickstart`** | User points to a folder/file of writing (`.md/.txt/.html/.eml/.mbox/.json/.jsonl`) to build `.replica/` | `python3 scripts/replica_run.py quickstart <dir> --out .replica [--author-filter "<sender>"]` |
| **2. `status`** | Before a personalized draft with an existing library | `python3 scripts/replica_run.py status --json` |
| **3. `pack --compact`** | With a library, before drafting an outbound message (`outreach` / `resume` / `email` / `sms` / `speech`) | `python3 scripts/replica_run.py pack --scene <scene> --compact [--to <name>] [--topic <kw>]` |
| **4. `check --stdin`** | Before showing any outbound draft, separate required repairs from contextual review | `printf '%s' "<draft>" \| python3 scripts/replica_run.py check --scene <scene> --review --json --stdin [--before <source>]` |
| **5. `ingest --stdin`** | User hands you a finalized text they love (*"这封才像我，学进去"*) — enforces fail-closed privacy + Layer-0/anti-slop quality gate before promoting as a gold exemplar & updating `lexicon.json` | `printf '%s' "<gold_text>" \| python3 scripts/replica_run.py ingest --scene <scene> --label "<tag>" --stdin --json` |
| **6. `critique` / `learn`** | User rejects/criticizes a phrase, calque, or grammar defect, OR asks to mine past coding-agent sessions | `python3 scripts/replica_run.py critique add --category voice\|structure\|substance\|taste\|layer0_grammar\|layer0_calque --scene <scene> --reason "<why>" --bad "<span_rejected>"` / `learn --from-sessions ~/.claude/projects --apply` |

---

## Mandatory Agent Reflexes (Zero-Exam Tacit Taste Extraction)

1. **Drafting Loop (`pack --compact` -> Draft -> `check --stdin`)**:
   - With a library, pull `--compact` context for the exact scene. Never mix private notes into formal messages. Without a library, work from the supplied facts only and do not claim to match the author's history.
   - Run `check --stdin --review --json`. For revisions include `--before <path>` or `--before-text`. Withhold privacy hits. Resolve `must_fix` and failed `fact_gate` before delivery. If facts cannot be recovered, ask rather than invent. Use `--strict` instead only for an explicit zero-warning audit.
   - Review `suggestions` and `review_locations` in this conversation, not a second model call. They are candidates even when `ok` is true. For `observe` report distribution only; `author` means retain by default. Never optimize a score or infer authorship.
   - Read each candidate with its immediate context. For `terminology`, unify names only if they denote the same object. For `colon`, distinguish announcements from fields, definitions and speech. For `parallel`, inspect the sentence group including preceding lines; retain procedures and deliberate parallels. For `logic`, check the stated relation against the preceding passage. Preserve real exclusions in contrasts. Never manufacture discontinuity.
   - Use `indicators.metrics` for the nine dimensions, not nine independent penalties. `suggestion_indices` references the existing suggestions once. Check `modifier` for a buried noun, and `parallel` for dense lists as well as repeated frames. Keep necessary enumerations. Do not infer renaming from lexical diversity, invent breaks between linked paragraphs, or score metaphors. For a detailed audit, assign each supplied `ids` entry one of its `choices` (use `uncertain` when unresolved); pass `{"sha256":"<indicators.sha256>","labels":{"<id>":"<choice>"}}` to `check --review --judgments labels.json` against the unchanged input. Leave missing labels pending. Never report unreviewed candidates as confirmed.
   - For a defensive lead, compare its information with the answer. Remove only a redundant preface. Keep the actual limits (what was not tested, what remains unknown), genuine warnings, and the difference between absence of evidence and evidence of absence.
   - For each finding record line, rule, decision (`edit`, `keep`, `false-positive`, `uncertain`) and reason. Keep uncertain cases. Change only a concrete defect or a demonstrated reading problem. Preserve qualifications, causality, author preferences, quotes and structure. Recheck against the original; revert changes in `changes` without a reason. For an audit, show counts, before → after examples and reasons for retained hits. For ordinary messages return the draft without an approval round.
   - For existing manuscripts, prefer an exact edit plan to regenerating paragraphs. Use `check source.md --edits plan.json --markdown --json` locally; each entry in `{"edits":[]}` has `line` (1-based), `old` (unique literal span in the original line), `new`, and `reason`. Do not send private text to another model. Respect `retained` (unsafe lines left unchanged), review `applied` against the source, and deliver `text` only after the gate passes. Never treat a factual limitation or change of ownership as filler. If the user requests alternatives, explain the tradeoff rather than silently overriding a retained line.
2. **Personal learning is opt-in.** When the author asks to save a correction or a final example, use `critique add` or `ingest` in their chosen library. Do not scan session logs or apply a learned rule without an explicit request. No library is needed for `check`.

---

## Secondary / Headless Commands (When Explicitly Requested)

- **L3 Delta Distillation**: `python3 scripts/replica_run.py distill` (appends transferable `## 4. L3` rules to `voice-card.md` without touching `holdout.json`).
- **Before→After Taste & Reference-Anchored Revision Diff**: `python3 scripts/replica_run.py score --before <old> <new>` / `python3 scripts/replica_run.py normative diff --source <old> --candidate <new>` (zero-false-alarm check for dropped numbers/tech anchors, eroded `假说/proposal` qualifiers, collapsed bullets, or newly injected Layer-0 calques/grammar bugs).
- **Headless BYOK**: `draft`, `rewrite --minimal --json` (exact edits with reasons), `rewrite` (full rewrite), `arena`. Use only when explicitly requested.
- **Full repository only**: `demo`, `eval` and default benchmark/example files require the source checkout. For a portable install use `arena tasks.json` with user-supplied tasks.

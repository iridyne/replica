---
name: replica
description: Four-layer personal replica and deterministic anti-slop toolkit. Use when building a `.replica/` identity/voice bundle (`quickstart` / `init --bundle`), packing privacy-filtered context for SMS/email/speech/calendar scenes (`pack`), gating drafts with `lint --config --privacy` and `verify-edit`, or learning habits from human edits (`learn`).
license: MIT
compatibility: Python 3.12+ with standard library only; works across Claude Code, Codex, Cursor, Antigravity, DeepSeek Harness, and any Agent Skills compatible runtime.
metadata:
  author: iridyne
  version: "0.2.0"
---

# Replica: 4-Layer Personal Identity & Outbound Gate Workflow

Replica turns scattered notes and past messages into an inspectable `.replica/` bundle, compiles privacy-filtered scene packets before drafting, and verifies every outbound draft with zero-LLM deterministic checks.

## One-Line Natural-Language Triggers (No CLI Memorization Needed)

When a user writes a short request matching any trigger below, run the mapped workflow automatically:

| User Says (Example) | Execute Automatically |
|---|---|
| `"帮我建个人副本"` / `"init replica from <dir>"` | `PYTHONPATH=src python3 -m replica quickstart <dir> --out .replica` (omit `<dir>` to trial with `examples/demo_corpus`) |
| `"用我的口吻回这条消息 / 微信给 <name>"` | `pack --scene sms --to <name>` -> draft short reply -> `lint --config .replica/replica.toml --register sms --plain-text` |
| `"用我的口吻写邮件 / 回复 <name> 关于 <topic>"` | `pack --scene email --to <name> --topic <topic>` -> draft upfront ask -> `lint --config .replica/replica.toml --register email --plain-text --strict` + `verify-edit` |
| `"写个简短发言稿 / 分享提纲，主题 <topic>"` | `pack --scene speech --topic <topic>` -> draft <=28-char spoken clauses -> `lint --config .replica/replica.toml --register speech --plain-text` |
| `"看下 <file.ics> 的日程冲突并帮我约改期"` | `pack --scene calendar --ics <file.ics>` -> draft using only verified free slots -> `lint --config .replica/replica.toml --plain-text` + `verify-edit` |
| `"从我的改稿记录 / git 历史里学习写作习惯"` | `PYTHONPATH=src python3 -m replica learn --from-pairs <dir>` (or `--from-ledger` / `--from-git`) and propose reviewed `replica.toml` updates |

*(If the package was installed into the active environment via `pip install -e . --no-deps`, `replica ...` can be called directly in place of `PYTHONPATH=src python3 -m replica ...`.)*

---

## Stage 0: Build `.replica/` Bundle (`quickstart` / `init --bundle`)

```bash
PYTHONPATH=src python3 -m replica quickstart <corpus_dir> --out .replica --register general
```

This creates:
- `replica.toml` & `voice-card.md` (measured L1 punctuation baseline + clean MMR exemplars with parent-child overlap removed)
- `identity.md` (split into `public`, `work`, and `private` visibility tiers)
- `privacy.toml` (outbound `blocked_terms` and `blocked_patterns`)
- `memory/projects.md`, `memory/people.md`, `memory/prefs.toml` (facts, recipient relationships, work hours & focus blocks)

## Stage 1: Pack Scene Context Before Drafting (`replica pack`)

Never dump an entire personal vault or diary directory into a drafting prompt. Pack only the current scene:

```bash
PYTHONPATH=src python3 -m replica pack .replica --scene email --to "<recipient>" --topic "<topic>"
PYTHONPATH=src python3 -m replica pack .replica --scene calendar --ics schedule.ics --to "<recipient>"
```

- `pack` automatically strips `<!-- visibility: private -->` sections and `<!-- private:start -->...<!-- private:end -->` blocks.
- Keep `nofluff` rules active while drafting: drop zero-fact filler, put the concrete ask in line 1, preserve numbers/dates/URLs verbatim, and match recipient intimacy from `memory/people.md`.

## Stage 2: Deterministic Gate Before Sending (`lint` + `verify-edit`)

Always check candidate text before returning a final message or email to the user:

```bash
PYTHONPATH=src python3 -m replica lint <draft.txt> --config .replica/replica.toml --plain-text --strict
PYTHONPATH=src python3 -m replica verify-edit <source_or_before.txt> <draft.txt>
```

- `--config .replica/replica.toml` automatically loads sibling `.replica/privacy.toml` when present (`--privacy` overrides it).
- Hard `DEFECT` blocks (`privacy-leak`, `unfilled-placeholder`, `chatbot-wrapper`, `plain-markdown-*`) always exit `1` and cannot be suppressed by `disabled_rules`.
- Scene-specific `SUGGESTION` rules flag `sms-formal-wrapper` (`sms`), `speech-long-breath` (>28 chars in `speech`), `zh-unprompted-negation`, `zh-three-step-pipeline`, and L1 punctuation drift.

## Stage 3: Zero-Friction Diff Evolution (`replica learn`)

Instead of requiring manual logging on every turn, extract deleted phrases and punctuation shifts directly from real folders or commits:

```bash
PYTHONPATH=src python3 -m replica learn --from-pairs <pairs_dir>
PYTHONPATH=src python3 -m replica learn --from-git <repo_dir> --max-commits 15
```

Review the emitted `[linter] extra_banned = [...]` suggestion with the user before writing it to `replica.toml`.

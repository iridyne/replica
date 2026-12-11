---
name: replica
description: Personal voice library compiler, BYOK LLM voice runner (`draft`/`rewrite`), and zero-LLM outbound gate (`pack`/`check`). Auto-discovers `.replica/` upward from CWD, strips private sections, and enforces anti-AI-slop, personal lexicon, privacy, and numeric/URL parity.
license: MIT
compatibility: Python 3.12+ with standard library only; works standalone with BYOK LLMs (OpenAI/DeepSeek/OpenRouter/Anthropic/Ollama) and across Claude Code, Codex, Cursor, Antigravity, DeepSeek Harness, and any Agent Skills compatible runtime.
metadata:
  author: iridyne
  version: "0.4.1"
---

# Replica: Agent-Native Personal Identity & Outbound Gate Workflow

Run Replica from **any working directory** without `PYTHONPATH` or temporary draft files using `scripts/replica_run.py`.  
`.replica/` is automatically discovered via `REPLICA_HOME`, walking upward from CWD, or `~/.replica/`.

## One-Line Natural-Language Triggers (2-Step Agent Loop)

| User Says | Execute Automatically |
|---|---|
| `"帮我建个人副本"` / `"init replica from <dir>"` | `python3 scripts/replica_run.py quickstart <dir> --out .replica` (L1+L2+L3 + 80/20 sealed `holdout.json`; supports `.md/.txt/.html/.eml/.jsonl`) |
| `"提炼我的 L3 表达与决策差量"` / `"distill my voice delta"` | `python3 scripts/replica_run.py distill` -> append 4-6 Delta-Only rules under `## 4. L3 Cognitive & Decision Delta` in `.replica/voice-card.md` |
| `"用 BYOK 模型按我的语气起草 / 改写"` | `python3 scripts/replica_run.py draft --scene email "<task>"` or `rewrite --scene email <file>` (supports `--dry-run`, OpenAI/DeepSeek/Anthropic/Ollama) |
| `"从我的 Claude Code / Codex 会话自动学习纠偏习惯"` | `python3 scripts/replica_run.py learn --from-sessions ~/.claude/projects` (add `--apply` to write into `.replica/critiques.jsonl`) |
| `"给这份稿件做信息论品味打分"` / `"score draft taste"` | `python3 scripts/replica_run.py score --stdin` (add `--before-text` to measure exact Before -> After gain in Log-Odds Surprisal, SFR, and unanchored claims) |
| `"盲测裸模型、通用去 AI 味和 Replica"` | `python3 scripts/replica_run.py arena --out-dir ./arena_run` (supports `--dry-run` and `--score-votes`) |
| `"用我的口吻回微信/短信给 <name>"` | `pack --scene sms --to <name>` -> draft short reply -> `check --scene sms --strict --json --text "<draft>"` |
| `"用我的口吻写邮件/回复 <name> 关于 <topic>"` | `pack --scene email --to <name> --topic <topic>` -> draft -> pipe draft to `check --scene email --strict --json --stdin` |
| `"写发言稿/口播提纲，主题 <topic>"` | `pack --scene speech --topic <topic>` -> draft (`<=28` chars/clause) -> pipe to `check --scene speech --strict --json --stdin` |
| `"看下 <file.ics> 的日程冲突并约改期"` | `pack --scene calendar --ics <file.ics>` -> draft with verified free slots -> `check --scene general --before-text "<slots>" --json --stdin` |
| `"从我的改稿对比 / git 历史学习写作习惯"` | `python3 scripts/replica_run.py learn --from-pairs <dir>` (or `--from-git <repo>`) and review candidate `replica.toml` rules |
| `"记一条审稿判例：<理由>"` | `python3 scripts/replica_run.py critique add --category substance\|structure\|voice --reason "<reason>"` |
| `"按我的判例做独立冷审稿"` | `python3 scripts/replica_run.py critique prompt --scene email --stdin` -> audit draft strictly against deterministic findings + `.replica/critiques.jsonl` |

---

## Step 1: Pull Only Current-Scene Context (`pack`)

```bash
python3 scripts/replica_run.py pack --scene sms --to "Alex"
python3 scripts/replica_run.py pack --scene email --to "Alex" --topic "Cache"
python3 scripts/replica_run.py pack --scene calendar --ics schedule.ics
```

- `pack` automatically locates `.replica/` and strips `<!-- visibility: private -->` sections and `<!-- private:start -->...<!-- private:end -->` blocks.
- Keep generation clean: put the ask first, drop filler, match recipient register, and preserve numbers/dates/URLs verbatim.

## Step 2: Atomic Self-Check Before Replying (`check`)

Never create temporary `/tmp/draft.txt` files just to check text. Pipe or pass candidate text directly into `check`:

```bash
printf '%s' "<candidate_draft>" | python3 scripts/replica_run.py check --scene email --strict --json --stdin
```

If rewriting an existing source text, include `--before-text` (or `--before <path>`) in the **same call** to enforce numeric/URL parity (`verify-edit`) simultaneously:

```bash
printf '%s' "<candidate_draft>" | python3 scripts/replica_run.py check --scene email --before-text "<source_facts>" --strict --json --stdin
```

- `check` automatically loads `.replica/replica.toml`, `.replica/privacy.toml`, and `.replica/lexicon.json` (personal zero-hit AI jargon gate when corpus `>= 5,000` chars) and outputs compact JSON (`ok`, `lexicon_active`, `must_fix`, `suggestions`, `fact_gate`).
- If `ok` is `false`, patch the exact flagged spans once and re-run `check` before showing output to the user.

## Step 3 (Optional): Critique Precedents (`critique`), Edit Learning (`learn`) & Eval (`eval`)

```bash
python3 scripts/replica_run.py critique add --scene email --category substance --reason "<why rejected>" --bad "<bad span>"
python3 scripts/replica_run.py critique prompt <draft.txt> --scene email
python3 scripts/replica_run.py learn --from-pairs <pairs_dir>
python3 scripts/replica_run.py eval
```

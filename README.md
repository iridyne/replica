# Replica

**Evidence-first personal voice distillation, bilingual stylometric profiling, and deterministic anti-AI-slop gating.**  
*零外部依赖的个人写作语料蒸馏、双语计量风格画像与确定性去 AI 味门禁工具链。*

---

## Why Replica Exists

Most LLM personalization and "humanizer" prompts fail for three documented structural reasons:

1. **Negative-Blocklist Attention Priming (`Stop-Slop-v2`)**: Injecting long forbidden-word lists into generation prompts pulls LLM attention toward those token neighborhoods, causing awkward synonyms, robotic compression, or stacked compound slogans.
2. **Post-Editing Loss of Voice (`ACL 2026`, `arXiv:2604.24444`)**: Even light AI polishing drags diverse personal writing back toward an impersonal corporate mean while dropping concrete metrics (`8000 QPS` dropped in pure-LLM benchmarks) or hallucinating fake specifics.
3. **Naïve Fine-Tuning Overfit (`arXiv:2610.09795`, `arXiv:2607.29238`)**: When a corpus is skewed (`~500` informal private notes vs. a handful of external emails), vanilla SFT/LoRA leaks diary register into formal outputs and hits an authorship plateau.

**Replica** separates drafting from inspection into a clean two-stage pipeline backed by empirical stylometry, verified open-source distillation blueprints, and zero-dependency Python 3.12+ checks.

---

## Two-Stage Architecture

```mermaid
flowchart TD
    A["Curated Voice Corpus + L1 Targets"] --> B["Stage 1: Positive-Basin Generation<br/>(Delta Moves + Layer-0 Floor + 3-5 Raw Exemplars)"]
    B --> C["Stage 2: Deterministic Gate (replica lint)<br/>Quote/Code Masked · Zero LLM Calls"]
    C --> D{"Track A Defect?<br/>(Placeholders, Chatbot Shells,<br/>Plain-Text Markdown Leaks)"}
    D -- Yes --> E["Hard Block (exit 1)"]
    D -- No --> F{"Track B Suggestion?<br/>(Noun-Stack Slogans, Buzzword >=3,<br/>Unprompted Antithesis, L1 Drift)"}
    F -- Hits --> G["Targeted Span Edit + verify-edit<br/>(Number/URL Parity + Anti-2nd-Order Slop)"]
    G --> C
    F -- Clean --> H["Approved Text + observer Diff Ledger<br/>(Typed Original -> Final Routing)"]
```

---

## CLI Quickstart (Python `>=3.12`, Zero Runtime Dependencies)

```bash
# Run directly with PYTHONPATH=src (or after `pip install -e . --no-deps`)
export PYTHONPATH=src

# 0. One-command zero-side-effect end-to-end demo (init -> profile -> lint -> verify-edit -> observe)
python3 -m replica.cli demo

# 1. Compile a corpus directory or file into replica.toml + voice-card.md (10-min onboarding)
python3 -m replica.cli init examples/demo_corpus --out private/kit --register general --shots 3

# 2. Measure L1 Chinese/bilingual stylometric profile (.md / .txt / note .html)
python3 -m replica.cli profile examples/sample_clean_zh.txt

# 3. Lint prose under Track A (Defect) + Track B (Suggestion) rules (--config or --register)
python3 -m replica.cli lint examples/sample_slop_zh.md --plain-text --strict
python3 -m replica.cli lint examples/sample_clean_zh.txt --config private/kit/replica.toml --plain-text --strict

# 3. Verify edit preserves numbers/URLs and avoids second-order "不是…而是…" swaps
python3 -m replica.cli verify-edit examples/sample_before.txt examples/sample_after.txt

# 4. Log original -> final human edit pairs into a local JSONL ledger
python3 -m replica.cli observe record-original examples/sample_slop_zh.md --ledger private/edits.jsonl --register cold-email
python3 -m replica.cli observe summary --ledger private/edits.jsonl
```

Run the test suite:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

---

## Research Dossier Index

All design choices rest on primary-source verification across open-source tools, empirical issues, and 2023–2026 papers:

| Document | Scope |
|---|---|
| [`ROADMAP.md`](ROADMAP.md) | Vision, cross-ecosystem synthesis, 5 core innovations, and M0–M4 milestones to generalize Replica for wider use |
| [`docs/research/second-identity-instantiation.md`](docs/research/second-identity-instantiation.md) | Evidence-first blueprint for instantiating a 4-layer personal replica across SMS, email, speeches, and calendar workflows |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | Portable `agentskills.io`-compliant workflow skill connecting `init`, `nofluff` drafting, `lint --config`, `verify-edit`, and `observe` |
| [`docs/research/architecture.md`](docs/research/architecture.md) | Standalone Stage-1 Positive Voice Spec + Stage-2 Deterministic Gate + `original -> final` Edit Loop + Sealed Holdout & Conditional `MIRROR-F` LoRA threshold |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | Primary-source survey of `13` anti-slop repos (`humanizer`, `Humanizer-zh`, `stop-slop`, `Stop-Slop-v2`, `shuorenhua`, `im-not-ai`, `deslopper`, `dislop`, `desloppify`, etc.), mechanisms `E01–E11`, counter-examples `CE01–CE08`, and 4 architecture options |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | Code & issue audit of `6` voice/persona distillation repos (`nuwa-skill`, `distilly`, `ex-skill`, `writing-dna-skill`, `writing-style-skill`, `written-voice-replication`), unified pipeline, and script bug analysis |
| [`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) | Verification of Google GKD (`arXiv:2306.13649`), Distilling Step-by-Step (`arXiv:2305.02301`), Gemma 2 KD (`arXiv:2408.00118`), Gmail Help Me Write status, and 2025–2026 style imitation papers |
| [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md) | Synthesis of Chinese de-AI skills (`nofluff.0x01.me`, `lieflat-less-ai-tone`, `human-writing`, `shuorenhua`, `speak-human-tw`, `qu-ai-wei`) and structural Track B linter calibration |

---

## Privacy & Non-Goals

- **No Personal Data in Repo**: `raw-corpus/`, `private/`, `*.html`, and `*.jsonl` are ignored by `.gitignore`. All checked-in examples under `examples/` are synthetic.
- **No AI-Detector Evasion**: Replica never targets probabilistic AI detectors (`Fast-DetectGPT`, etc.) or synonym-spinning evasion; it enforces factual conservation, clean structural rhythm, and author voice consistency.

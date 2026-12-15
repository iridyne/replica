# Replica Real-Prose & Multi-Register Benchmark (`replica-zh-bilingual-v1`)

> **Purpose**: Empirically measure false-positive rates on genuine pre-LLM human engineering prose and register-specific fixtures alongside Track A/B detection recall and edit-parity accuracy. Every fixture hash is pinned in [`manifest.toml`](manifest.toml).

---

## 1. Dataset Composition (`55` Pinned Fixtures)

| Suite | Count | Scope & Provenance | Gate Metric |
|---|---:|---|---|
| **`human_clean` (`pre_llm_open`)** | `9` | Unmodified prose excerpts mechanically stripped from `<= 2021-12-31` MIT / Apache-2.0 open-source Chinese repos (`vuejs/cn.vuejs.org`, `ant-design/ant-design`, `pingcap/docs-cn`, `oceanbase/oceanbase`, `fatedier/frp`, `Snailclimb/JavaGuide`, `alibaba/arthas`, `rust-lang-cn/book-cn`, `hexojs/site`) with pinned commit SHAs, licenses, and URLs | Structural FP `<= 5.0%` |
| **`human_clean` (`curated_register`)** | `15` | Synthetic clean human baseline fixtures covering `email` (`5`), `sms` (`4`), `speech` (`3`), and `notes` (`3`), including tricky boundaries (`<img>` HTML tags, quoted buzzword specimens, valid metadata headers, bare `原文：` labels) | Structural FP `<= 5.0%` |
| **`ai_slop`** | `25` | Negative fixtures targeting every Track A defect (`unfilled-placeholder`, `chatbot-citation-leak`, `chatbot-wrapper`, `plain-markdown-bold`, `privacy-leak`), all 17 Track B structural patterns (including contrast crutches, narrator signposts, PR-spin fake tradeoffs, meta-colon cues, light-verb padding, anthropomorphic metaphors, era/rally clichés, essay enum scaffolds, and translationese shells), `sms-formal-wrapper`, and `speech-long-breath` | Recall `>= 90.0%` |
| **`edit_pairs`** | `6` | `3` valid fact-preserving rewrites + `3` invalid edits (metric dropped, fabricated URL added, `不是…而是…` second-order swap) evaluated via `verify-edit` | Accuracy `== 100.0%` |

*License boundary*: Pre-2022 excerpts in `human_clean/H01`–`H09` retain their original MIT or Apache-2.0 open-source licenses and full attribution in [`manifest.toml`](manifest.toml).

---

## 2. Calibrated Findings (`2026-12-11`)

Running this real-prose suite against unmodified pre-2022 engineering docs plus real multi-register personal corpora drove three concrete calibrations:

1. **Structural FP reduced from `20.8%` to `0.0%` (`0/24`)**:
   - `zh-long-pre-modifier`: possessive chains (`你的……你的……`) and short multi-`的` nouns (`不同……的……`) triggered false warnings on explanatory docs (`TiDB`, `OceanBase`, `frp`, `JavaGuide`). Tightening possessive exclusions, HTML-tag masking, bare colon-label lookaheads (`原文：`), and length bounds removed every false hit.
   - `zh-unprompted-negation`: plain factual comparisons (`表面运行返回 0 状态码，实际字段早就被跳过了`) matched `表面……，实际`, whereas authentic AI clichés use `表面上看……，实际上/实则` or `不在于……而在于`.
2. **Bilingual sentence splitting & small-sample L1 floor (`25.0%` -> `16.7%` global strict FP)**:
   - Added bilingual sentence splitting (`split_sentences`) and CJK-equivalent sentence units (`effective_sentence_units`: `1.0` per CJK char, `0.42` per ASCII non-ws char) so crisp English emails never falsely trip Chinese `75`-char monotony caps.
   - Added small-sample raw count floors (`、: 4`, `；: 2`, `——: 2`, `（）：3`) so 1–3 normal punctuation marks in short notes never blow up per-1k-char density ratios, dropping global strict FP on pre-2022 encyclopedia prose from `6/24 (25.0%)` to `4/24 (16.7%)`.
3. **OSS-verified Chinese AI-slop recall (`19/25` -> `25/25`, `100.0%`)**:
   - Added 6 empirically verified zero-FP Chinese AI-slop rules (`zh-meta-colon-cue`, `zh-light-verb-padding`, `zh-anthropomorphic-metaphor`, `zh-era-or-rally-cliche`, `zh-essay-enum-scaffold`, `zh-translationese-shell`) and expanded mid-paragraph throat-clearing/closer checks while keeping structural FP at `0.0%` (`0/24`).

*(Global strict FP on pre-2022 encyclopedia prose remains `16.7%` (`4/24`) because formal manuals legitimately use more `、` / `——` / `（）` than casual messages—confirming why authors should generate personalized `replica.toml` limits via `replica quickstart` rather than enforcing global caps.)*

---

## 3. Reproducible CLI Commands

```bash
# Run full pinned benchmark suite (verifies all 55 SHA-256 checksums first)
PYTHONPATH=src python3 -m replica eval

# JSON report for automated gates
PYTHONPATH=src python3 -m replica eval --json

# Measure false-positive rate over any local personal corpus directory
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 4. Additional Offline Studies

- `benchmarks/paired_rules.py`: Document-level paired rule falsification grouped by `(author, scene, model)` (no raw text emitted).
- `benchmarks/writing_utility/`: 30-task × 3-model × 3-condition Chinese writing & minimal-edit study (`writing_tasks.json`, `writing_study.py`, `edit_utility.py`, `compare_lieflat.py`, `writing_runs/`, `edit_runs/`). Local third-party comparison caches (`comparison_runs/`, `author_trial/`) stay gitignored. See [`docs/research/writing-utility.md`](../docs/research/writing-utility.md).

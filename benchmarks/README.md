# Replica Real-Prose & Multi-Register Benchmark (`replica-zh-bilingual-v1`)

> **Purpose**: Empirically measure false-positive rates on genuine pre-LLM human engineering prose and register-specific fixtures alongside Track A/B detection recall and edit-parity accuracy. Every fixture hash is pinned in [`manifest.toml`](manifest.toml).

---

## 1. Dataset Composition (`49` Pinned Fixtures)

| Suite | Count | Scope & Provenance | Gate Metric |
|---|---:|---|---|
| **`human_clean` (`pre_llm_open`)** | `9` | Unmodified prose excerpts mechanically stripped from `<= 2021-12-31` MIT / Apache-2.0 open-source Chinese repos (`vuejs/cn.vuejs.org`, `ant-design/ant-design`, `pingcap/docs-cn`, `oceanbase/oceanbase`, `fatedier/frp`, `Snailclimb/JavaGuide`, `alibaba/arthas`, `rust-lang-cn/book-cn`, `hexojs/site`) with pinned commit SHAs, licenses, and URLs | Structural FP `<= 5.0%` |
| **`human_clean` (`curated_register`)** | `15` | Synthetic clean human baseline fixtures covering `email` (`5`), `sms` (`4`), `speech` (`3`), and `notes` (`3`), including tricky boundaries (`<img>` HTML tags, quoted buzzword specimens, valid metadata headers, bare `原文：` labels) | Structural FP `<= 5.0%` |
| **`ai_slop`** | `19` | Negative fixtures targeting every Track A defect (`unfilled-placeholder`, `chatbot-citation-leak`, `chatbot-wrapper`, `plain-markdown-bold`, `privacy-leak`), all 11 Track B structural patterns (including variant contrast crutches, narrator signposts, and PR-spin fake tradeoffs), `sms-formal-wrapper`, and `speech-long-breath` | Recall `>= 90.0%` |
| **`edit_pairs`** | `6` | `3` valid fact-preserving rewrites + `3` invalid edits (metric dropped, fabricated URL added, `不是…而是…` second-order swap) evaluated via `verify-edit` | Accuracy `== 100.0%` |

*License boundary*: Pre-2022 excerpts in `human_clean/H01`–`H09` retain their original MIT or Apache-2.0 open-source licenses and full attribution in [`manifest.toml`](manifest.toml).

---

## 2. Calibrated Findings (`2026-12-04`)

Running this real-prose suite against unmodified pre-2022 engineering docs immediately exposed two real-world false-positive patterns (`20.8%` -> `0.0%` structural FP after fix):

1. `zh-long-pre-modifier`: possessive chains (`你的……你的……`) and short multi-`的` nouns (`不同……的……`) triggered false warnings on explanatory docs (`TiDB`, `OceanBase`, `frp`, `JavaGuide`). Tightening possessive pronoun exclusions, HTML-tag masking, bare colon-label lookaheads (`原文：`), and modifier length bounds eliminated every false hit while keeping `100.0%` (`16/16`) recall on genuine AI slop.
2. `zh-unprompted-negation`: plain factual comparisons (`表面运行返回 0 状态码，实际字段早就被跳过了`) matched `表面……，实际`, whereas authentic AI essay clichés use `表面上看……，实际上/实则`.

*(Notice that **strict FP** including uncalibrated global `l1-punctuation-drift` sits at `25.0%` (`6/24`) on pre-2022 encyclopedia prose because technical docs use more `、` / `——` / `（）` than casual prose — confirming why authors should generate personalized `replica.toml` limits via `replica quickstart` or `replica init` rather than forcing global caps.)*

---

## 3. Reproducible CLI Commands

```bash
# Run full pinned benchmark suite (verifies all SHA-256 checksums first)
PYTHONPATH=src python3 -m replica eval

# JSON report for CI gates
PYTHONPATH=src python3 -m replica eval --json

# Measure false-positive rate over any local personal corpus directory
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

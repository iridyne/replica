# Anti-Slop Benchmark & Engineering Survey

A consolidated primary-source benchmark of **13 anti-AI-slop repositories**, their architectural mechanisms (`E01–E11`), empirical counter-examples (`CE01–CE08`), and the architectural selection matrix powering Replica's Stage-2 deterministic gate.

All repository metrics (`stars`, `open_issues`, `pushed_at`, `license`, `head_sha`) were retrieved live via `gh api` (`2026-11-27`). Every cited file was directly inspected.

---

## 1. Surveyed Repositories (Live Snapshot · `2026-11-27`)

| ID | Repository | Stars | Open Issues | License | Last Pushed | Head SHA | Role in Ecosystem |
|---|---|---|---|---|---|---|---|
| **S01** | [`blader/humanizer`](https://github.com/blader/humanizer) | 74,055 | 9 | MIT | `2026-11-19` | `a32f244073` | English prose humanizer skill (`v4.0.0`, 26 patterns, Wikipedia + `arXiv:2606.04177`) |
| **S02** | [`op7418/Humanizer-zh`](https://github.com/op7418/Humanizer-zh) | 23,889 | 34 | MIT | `2026-09-23` | `f4518a8eab` | Chinese humanizer skill (31 patterns + `check_structure.py`) |
| **S03** | [`hardikpandya/stop-slop`](https://github.com/hardikpandya/stop-slop) | 19,245 | 59 | MIT | `2026-03-17` | `8da1f03018` | Structural anti-slop skill + 5-dimension `35/50` rubric |
| **S04** | [`petergyang/no-ai-slop`](https://github.com/petergyang/no-ai-slop) | 13,836 | 29 | MIT | `2026-09-02` | `000650b156` | Separate `detect` / `edit` workflow, Portability Test, `eval.md` gate |
| **S05** | [`epoko77-ai/im-not-ai`](https://github.com/epoko77-ai/im-not-ai) | 6,800 | 20 | MIT | `2026-11-23` | `e9793d75a5` | Korean hybrid pipeline (`route_hint`, lexical layer, post-LLM restore) |
| **S06** | [`peteromallet/desloppify`](https://github.com/peteromallet/desloppify) | 4,168 | 331 | `NOASSERTION` | `2026-10-27` | `3a7735d531` | Hybrid mechanical/LLM harness with strict-vs-lenient anti-gaming scoring |
| **S07** | [`MrGeDiao/shuorenhua`](https://github.com/MrGeDiao/shuorenhua) | 2,812 | 3 | MIT | `2026-11-26` | `709acdd71e` | Chinese rewrite & `revision` skill with frozen blind eval harness (`v2.7.1`) |
| **S08** | [`peakoss/anti-slop`](https://github.com/peakoss/anti-slop) | 872 | 18 | AGPL-3.0 | `2026-04-15` | `57858eead4` | GitHub Action PR gate (`34` deterministic checks, `max-failures` threshold) |
| **S09** | [`LifelongLazyLearner/qu-ai-wei`](https://github.com/LifelongLazyLearner/qu-ai-wei) | 790 | 4 | MIT | `2026-11-24` | `ebd0abd1ea` | Simplified Chinese full-architecture rewrite skill (fact ledger + argument graph) |
| **S10** | [`Chaosman-One/Stop-Slop-v2`](https://github.com/Chaosman-One/Stop-Slop-v2) | 23 | 1 | MIT | `2026-03-22` | `85367f21eb` | Positive-routing skill proving negative-list attention priming failure |
| **S11** | [`jv-k/deslopper`](https://github.com/jv-k/deslopper) | 3 | 6 | MIT | `2026-11-04` | `584f81725a` | Zero-dep Python Markdown linter + `Digest` preservation `eval` |
| **S12** | [`dislop-ai/dislop`](https://github.com/dislop-ai/dislop) | 2 | 8 | Apache-2.0 | `2026-11-27` | `a57e9a86d6` | Node.js micro-kernel (`Defect` vs `Suggestion`, `fact-gate.mjs`, `verifyFix()`, ZH packs) |
| **S13** | [`dteirney/vale-agent-prose`](https://github.com/dteirney/vale-agent-prose) | 1 | 4 | `NOASSERTION` | `2026-11-20` | `9b06689c66` | Multi-package Vale wrapper + Claude Code hook |

---

## 2. Verified Architectural Mechanisms (`E01–E11`)

### Generation & Positive Routing
- **E01 · Context-Loading Cost & `route_hint` Triage (`im-not-ai`)**: Deterministic pre-scoring assigns `light` (`1` call), `standard` (`2`), or `heavy` (`3+`); chunking a 10,000-char text into 7 calls burned `610K` tokens vs `134K` in a single pass (`4.5x` cost) with equal quality.
- **E02 · Positive Basin Derivation (`Stop-Slop-v2`, `stop-slop#10`)**: Drops **all** negative phrase lists from generation prompts; requires silent completion of `readerProfile`, `registerTarget`, `sceneAnchor`, `textureConstraint`, optional positive-redirect `antiPattern`, and 6 simultaneous presence rules (`Human Subject`, `Material Anchor`, `Single-Pass Assertion`, `Rhythm Variation`, `Register Lock`, `Earned Emphasis`).
- **E03 · Voice Protection & Minimal Edits (`humanizer`, `Humanizer-zh#38`, `shuorenhua`)**: `humanizer` warns against injecting fake casual personality over formal registers; `shuorenhua` prohibits gratuitous synonym swapping and preserves authorial judgments unless hype removal is explicitly requested.
- **E04 · Structural AI Tells Beyond Wordlists (`dislop` Brand Guide, `no-ai-slop`)**: `dislop` passed its own `--no-llm` wordlist check (`0 findings`) yet sounded AI-written due to 3-clause semicolon pitches, aphorism closers, roleplay jargon, and split comma headlines. `no-ai-slop` adds the **Portability Test**: cut or specify any sentence that could apply unchanged to any other person or product.

### Deterministic Detection & Rule Scoping
- **E05 · Dual-Track Isolation (`dislop`, `deslopper`, `anti-slop`)**: `dislop` separates objective failures (`Defect`: placeholders, `[oaicite:1]`, chatbot shells, dead links -> `exit 1`) from style patterns (`Suggestion` -> always `exit 0`). `deslopper` excludes ambiguous technical terms (`vector`, `primitive`, `surface`, `harness`) from naive regex presets. `anti-slop` gates action behind `max-failures: 4` across `34` checks.
- **E06 · Co-Occurrence Clustering & Specimen Masking (`humanizer`, `im-not-ai#119`, `dislop`)**: Mask inline code and quoted specimen strings (`"..."`, `「...」`) before checking buzzwords; fire lexical clusters only when multiple hits (`>=3` terms in `dislop`) or `>=2` independent families (`im-not-ai#119`) trigger together.
- **E07 · Chinese-Specific Structural AI Tells (`Humanizer-zh` PR #39, `im-not-ai v2.4.8`, `dislop`)**: Key Chinese AI patterns differ sharply from English tells:
  1. Trailing significance/slogan clauses appended after complete facts;
  2. Unprompted `"不是 A，而是 B"` dramatic reversals;
  3. Particle-stripped 3+ unlinked noun chains (`im-not-ai v2.4.8` found stripping `"的"`/`"적"` creates unreadable compressed noun stacks);
  4. Left-branching attributive overload (`层叠的“的”`) and empty progressive verbs (`进行 + 动词`, `在……的背景下`).
- **E08 · Security & Prompt-Injection Sandboxing (`humanizer`, `shuorenhua`, `qu-ai-wei`, `dislop`)**: Input text is isolated inside escaped tags (`<untrusted_document>`) and treated strictly as inert data rather than executable instructions; `qu-ai-wei` scans for leaked secrets/API tokens before editing.

### Post-Edit Parity, Restoration & Blind Eval
- **E09 · Deterministic Number/Structure/Polarity Gates (`dislop`, `deslopper`, `Humanizer-zh`, `shuorenhua`)**: `dislop/fact-gate.mjs` blocks dropped or newly invented numbers, units, URLs, inline code, and modal/polarity reversals (`allows -> blocks`, `up to -> at least`). `deslopper/digest.py` asserts exact structural parity across `front_matter`, `headings`, `fences`, `table_rows`, and `links`.
- **E10 · Deterministic Restoration & Second-Order Rejector (`im-not-ai v2.4`, `dislop`)**: `im-not-ai/lexical_layer.py` deterministically rolls back edited sentences that introduce new cliché words absent from source; `dislop/verifyFix()` rejects rewrites that swap surface clichés for `"不是…而是…"`.
- **E11 · Frozen Blind Evaluation (`shuorenhua v2.7.1`, `desloppify`)**: `make_blind.py` strips case type labels and shuffles with a fixed seed; requires `<10%` false-edit harm on human texts alongside mandatory positive-edit gain cases so models cannot game evals by returning inputs unchanged.

---

## 3. Mandatory Counter-Examples & Failure Modes (`CE01–CE08`)

| ID | Failure Mode | Primary Evidence | Root Cause |
|---|---|---|---|
| **CE01** | **Negative-Blocklist Attention Priming** | `stop-slop#10`, `Stop-Slop-v2` | Long banned-phrase lists in drafting prompts pull LLM attention toward forbidden basins, yielding awkward synonyms or over-compressed noun stacks. |
| **CE02** | **Single-Metric False-Positive Explosion (`53.6%`)** | Pebblous Teardown on `im-not-ai` (`#110/#119/#121`) | Pre-ChatGPT 2020 human essay hit `6/6` risk from personal comma cadence (`83.3%`); `285/532 (53.6%)` clean human texts flagged `high` until multi-family caps & genre baselines reduced false positives to `0/532`. |
| **CE03** | **English Metric Misapplication on Chinese** | `Humanizer-zh#38` (`560k` EN + `1.84M` ZH) | Em-dash density varies `>20x` inside human textbooks (`0.00–2.34`); Chinese human 3/4-char parallel phrases occur `2x–10x` **more** than MT—blanket bans damage natural Chinese. |
| **CE04** | **Pure-LLM Rewrites Drop Metrics (`7/15` Pass)** | `Humanizer-zh#37` (`zhangxin840`) | Pure LLM rewriting cleared only `7/15 (46.7%)`, leaking `**bold**` formatting and **dropping `8000 QPS`** until deterministic pre/post fact diffing lifted pass rate to `10/15`. |
| **CE05** | **Hallucinated Fake Concrete Specifics** | `Humanizer-zh#37` (`LIghtJUNction`) | Instructing an LLM to "sound specific and human" caused `Humanizer-zh` examples to invent `"开了三年"` and `"5000 例病历"`. |
| **CE06** | **Prompt-Only Negative Rule Variance** | `im-not-ai v2.4` (L480) | Prompting not to add clichés swung between `6` and `17` newly injected documents across two identical runs. |
| **CE07** | **Skill Skipping & Checklist Drift** | `shuorenhua v2.7.0 / v2.7.1` | On short prompts (`B-33`), models skipped external `references/` guides; on long checklists, models averaged `3.88` baseline semantic slips per doc. |
| **CE08** | **Zero-Linter-Finding False Security** | `dislop` Brand Guide, `Humanizer-zh#18` | Even at `0` lexical hits, structural symmetry and aphorism closers trigger human "AI radar"; both projects caught their own READMEs failing their own skills. |

---

## 4. Architectural Selection Matrix

| Dimension | Option A: Negative-List Prompt Only | Option B: Positive Two-Stage Prompting | Option C: Deterministic Linter Only | Option D (Replica): Positive Stage 1 + Dual-Track Deterministic Gate + Diff Loop |
|---|---|---|---|---|
| **Generation Fluency** | Low–Medium (priming & compression) | High | N/A | **High** (blocklists absent during drafting) |
| **Structural Control** | Weak (cliché swaps) | Strong flow, subtle cliché leaks | Strong mechanical flags | **Strongest** (Stage-2 patterns + `verify_edit`) |
| **Metric & URL Parity** | Unreliable (`7/15` pass) | Moderate | **Guaranteed** | **Guaranteed** (`verify_edit()` deterministic diff) |
| **False Positive Risk** | High on single words | Low | Moderate unless scoped | **Controlled** (quote masking + `>=3` cluster) |
| **Token Cost** | High (bloated blocklists) | 2 LLM calls | **0 tokens (`<50ms`)** | **Optimal** (`<50ms` Stage-2 gate always; LLM only on edits) |

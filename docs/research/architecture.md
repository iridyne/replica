# Replica Architecture Specification (`v0.1`)

Replica decouples **Stage 1 Positive Voice Generation**, **Stage 2 Deterministic Anti-Slop Gating**, and **Stage 3 Typed Edit-Diff Evolution** so personal style transfer never triggers negative-list priming (`Stop-Slop-v2`), post-editing loss of voice (`arXiv:2604.24444`), or diary-register leakage (`distilly#134`, `ex-skill#76`).

---

## 1. End-to-End Architecture

```mermaid
flowchart TD
    C["Multi-Context Corpus<br/>(Notes + External Writing + Prior Diffs)"] --> P["replica profile<br/>L1 Stylometry per Register"]
    P --> S1["Stage 1: Positive Voice Basin<br/>Delta Moves + Layer-0 Floor + 3-5 Diverse Exemplars"]
    S1 --> D["Draft Generation<br/>(Zero Negative Blocklists in Context)"]
    D --> L["Stage 2: Deterministic Gate (replica lint)<br/>Quote/Code Masked · Zero LLM Calls"]
    L --> TA{"Track A Defect?<br/>(Placeholders, Chatbot Shells,<br/>Plain-Text Markdown Leaks)"}
    TA -- Yes --> FA["Hard Block (exit 1)"]
    FA --> L
    TA -- No --> TB{"Track B Suggestion?<br/>(Noun-Stack Slogans, Buzzwords >=3,<br/>Unprompted Antithesis, L1 Drift)"}
    TB -- Hits --> FB["Targeted Span Patch + replica verify-edit<br/>(Number/URL Parity + Anti-2nd-Order Slop)"]
    FB --> L
    TB -- Clean --> OUT["Approved Output + replica observe"]
    OUT --> ED["Human Final Edit / Send"]
    ED --> DIFF["MD5-Paired JSONL Ledger"]
    DIFF --> ROUTE{"Typed Diff Routing"}
    ROUTE -- "Fact / Layer-0" --> U0["Update SSOT / Layer-0 Floor"]
    ROUTE -- "Voice / Cadence (>=2x)" --> U1["Swap Exemplar / Tune L1 (Never Append-Only)"]
    ROUTE -- "New Slop Tell" --> U2["Add Exclusively to Stage-2 Linter"]
    U0 --> CAL["Calibration: Sealed Holdout + Blind Comparison"]
    U1 --> CAL
    U2 --> CAL
    CAL --> S1
```

---

## 2. Stage 1 — Zero-Blocklist Positive Voice Basin

To prevent attention priming (`stop-slop#10`) and prompt saturation (`>20` rules collapse adherence per `aaddrick`), Stage-1 drafting prompts receive **only** positive routing anchors:

1. **Delta-Only Cognitive & Argumentation Moves (`<=5–8` Tier-1 rules, `<300` tokens)**
   - Apply the `nuwa-skill` **Delta Criterion**: omit generic writing platitudes (*"write concisely"*, *"use first principles"*) that any base LLM already follows. Include only distinctive authorial moves where the target author's reasoning cadence or evidence discipline differs systematically from default LLM outputs.
2. **Layer-0 Behavioral Floor (`<=6` concrete `situation -> behavior` rules)**
   - Placed at top prompt priority (`ex-skill` Layer 0, `distilly` concrete rules) to preserve authorial epistemic honesty, boundary stances, and non-flattening constraints—never written as long lexical banned-word lists.
3. **Register-Calibrated L1 Rhythm Contract (`Floor–Target–Ceiling`)**
   - Computed per context via `replica profile` (normalized per `1,000` non-whitespace characters): sentence length median/mean/SD, burstiness $B = (\sigma - \mu)/(\sigma + \mu)$, clause length median, punctuation rates (`，。？！、；：——（）「」`), list frequency, and English-Chinese code-switching ratio.
   - **Register Bridge**: Informal note corpora (e.g., personal memos) and formal outputs (emails, technical posts, articles) are profiled **separately**. Only transferable syntactic invariants enter external registers; diary venting and spoken ASR fillers are quarantined before exemplar selection.
4. **3–5 Stylistically Diverse Verbatim Exemplars**
   - `arXiv:2509.24930` proves statistical style summaries alone score `3.1%–6.9%` authorship verification, whereas few-shot/completion hits `91%–100%`.
   - Pick **stylistically diverse** `80–300` char excerpts (`arXiv:2509.14543` proves `+Sim ctrl` topical clustering *hurts* attribution `69.3% -> 36.0%`), optionally seeding the opening 1–2 sentences (`+Snippet`).

---

## 3. Stage 2 — Deterministic Dual-Track Gate (`linter.py` + `verify_edit`)

Negative bans and lexical anti-slop rules live exclusively post-hoc in deterministic Python (`<50ms`, zero API tokens):

1. **Specimen & Code Masking (`mask_protected_spans`)**:
   - Mask fenced code blocks, inline code, URLs, and quoted specimens (`"..."`, `“...”`, `「...」`) before running prose rules (`im-not-ai v2.4.1`, `dislop`) so quoting a negative example or citing a technical string never false-triggers.
2. **Track A (`Defect`, exit `1`)**:
   - Unfilled placeholders (`[TODO...]`, `[insert ...]`, unfilled bracket tokens).
   - Stray assistant wrappers (`当然可以！`, `希望以上内容对您有所帮助`, `I hope this helps`).
   - Leaked internal citation markers (`[oaicite:N]`).
   - In `--plain-text` mode (emails/messages): leaked Markdown bold (`**`), backticks (`` ` ``), headings (`# `), or quote prefixes (`> `).
   - Caller-supplied hard redlines (`--ban-file`).
3. **Track B (`Suggestion`, exit `0`, or exit `1` under `--strict`)**:
   - **Compressed Noun-Stack + Slogan Verbs (`zh-noun-stack-slogan`)**: clauses chaining `包括/通过/基于 ... 校验/白名单/机制 + 阻断/保证/确保/打通`.
   - **Paragraph Buzzword Co-Occurrence (`zh-buzzword-cluster`)**: `>=3` distinct corporate/AI clichés (`抓手/赋能/闭环/底座/心智/组合拳/跃迁/破局/矩阵/势能`) in a single unquoted paragraph—avoiding single-word false positives on legitimate technical terms (`闭环控制`).
   - **Unprompted Second-Order Antithesis (`zh-unprompted-negation`)**: unprompted `"不是…而是…"` / `"并非…而是…"` dramatic reversals.
   - **Throat-Clearing Openers & Moralizing Closers (`zh-throat-clearing`, `zh-moralizing-closer`)**.
   - **L1 Punctuation & Burstiness Drift (`l1-punctuation-drift`)**: alerts when formal text spikes `、` (`>3.5/1k`), `；` (`>1.0/1k`), `——` (`>0.5/1k`), or `（）` (`>3.0/1k`), or strings `3+` consecutive long (`>75`-char) sentences without punctuation breaks.
   - **DNA Precedence**: If an author's calibrated L1 profile intentionally authorizes a trait (e.g., occasional short-line parallelisms in formal specs), custom L1 bounds override generic flags (`lieflat-less-ai-tone`).
4. **Post-Edit Conservation & Regression Guard (`verify_edit`)**:
   - Compares `before` vs `after` edits to block silently dropped numeric+unit tokens (`8000 QPS` drop in `Humanizer-zh#37`), newly fabricated URLs/numbers (`CE05`), and second-order cliché swaps (`dislop` `verifyFix()`).

---

## 4. Stage 3 — Typed Diff Loop, Sealed Holdouts & Optional `MIRROR-F`

1. **Bug-Fixed `original -> final` Ledger (`observer.py`)**:
   - Avoids `writing-style-skill/improve.py`'s truncation (`[:3000]` slicing), hardcoded paths, and append-only bloat.
   - Pairs every full-text `original` draft with its `final` human-edited text via SHA-256 `entry_id` and MD5 `content_hash` in JSONL, recording `no_change: true` when accepted cleanly.
   - Routes every recurring human fix into 3 typed buckets (`fact/layer-0` vs `voice` exemplar swap vs `stage-2` linter rule), pruning/replacing stale entries instead of infinite append-only concatenation.
2. **Sealed Holdout Calibration (`holdout`)**:
   - Reserves `3–5` unseen test prompts strictly outside Stage-1 specs (`nuwa-skill#95` anti-circularity) and strips identity hints during two-arm checks to prevent the "Authenticity Gap" (`arXiv:2604.24444`: $r=0.244$ correlation between human self-perceived authenticity and true stylistic proximity).
3. **Threshold for Optional Local `MIRROR-F` LoRA**:
   - **Default**: Stay Zero-Training Prompt/Exemplar + Deterministic Gate while target-register approved samples are `<20–50` or while corpus register is heavily skewed (`~500` private notes vs `<10` formal samples).
   - **Escalation Criterion**: Train a compact local adapter (on-policy $\mathrm{JSD}_{0.5}$ + grounded focal anchoring per `arXiv:2610.09795`, *not* naive SFT) only after collecting `>=20–50` curated target-register samples AND proving blind holdout lift over Stage-1 prompting + Stage-2 gating.

# From-Zero Methodology: Compiling Your Own Language Normative Mask (`de-ai-mask-methodology.md`)

> **Core Positioning:** Replica does **not** ship a pre-baked author persona or any author's private corpus. It ships an open, zero-dependency **from-zero compiler and review methodology** so any writer or engineer who owns a local corpus (notes, emails, Markdown posts, HTML note exports) and is willing to invest a few rounds of real edits can compile their **own Language Normative Mask** for AI agents.

---

## 1. Why Generic Humanizers & Naive Classifiers Still Sound Like AI

Two empirical findings explain why swapping buzzwords or fine-tuning on uncurated notes fails:

1. **Structure outlives surface synonyms (`SLOPSHAPE` / `StoryScope`)**:
   - Even after human editors rewrite surface phrasing, structural classifiers still identify AI prose at high accuracy (`>93%` macro-F1 in 2026 benchmarks) because LLM drafts retain telltale **discourse architecture**:
     - **Self-announcing signposts**: *"核心做了两件事："*, *"难点集中在三个环节："*, *"不过缺点也很明显，……"*;
     - **Variant contrastive crutches**: *"没上 X，而是自己做了 Y"*, *"并非 A，而是 B"*;
     - **Mannered insider metaphors**: synthetic two-character jargon that an author never uses in real life, substituted where a plain literal word exists;
     - **Asymmetric PR-spin tradeoffs**: stating *"好处是 X"* and then disguising the downside as a strategic virtue (*"时代局限"*, *"故意放弃"*, *"战略取舍"*) instead of naming a blunt operational limitation.
2. **Register & Topic Confounding Breaks Naive Personal Classifiers**:
   - Most personal corpora are heavily skewed toward **spoken or stream-of-consciousness notes** (e.g., voice-dictated memos packed with filler tokens like `"那个"` / `"感觉"`), whereas target outbound scenes are formal emails or technical replies.
   - Training a naive word/char n-gram classifier or LoRA directly on *raw notes vs. formal AI drafts* learns two fatal shortcuts: it mistakes **spoken fillers** for "human voice" and mistakes **target-domain technical nouns** for "AI slop."
3. **Stylometric Filters Cannot Audit Technical Substance**:
   - A paragraph bragging about commodity boilerplate (code any LLM writes in 30 seconds) or unanchored private percentages can pass every syntax and punctuation check cleanly. **Substance value** and **linguistic voice** must be audited on separate tracks.

---

## 2. Three Golden Methods Built Into Replica

### Method 1 — Fix Structural Architecture Before Word Choice
- Remove narrator signposting, meta-announcements, variant `没用/不是…而是…` reversals, and tidy semicolon bow-tie endings first.
- Enforce **literal wording over mannered metaphors**: instead of relying on a one-size-fits-all static banlist that punishes authors who genuinely use a word, Replica compiles a privacy-safe **`lexicon.json`** from **your own corpus** (`>= 5,000` non-whitespace chars). Any candidate AI mannered-prose term with **0 hits in your own writing** triggers `personal-oov-jargon`, while terms you legitimately use stay untouched.
- Enforce **honest tradeoff symmetry**: if a draft opens with `好处是/优点是`, require a concrete, unvarnished downside (not RLHF spin like `时代局限` / `故意放弃`).

### Method 2 — Positive-Basin Continuation Over Post-Hoc Polishing
- `ACL 2026` (`arXiv:2604.24444`) showed that polishing a generic LLM draft leaves the result significantly closer to raw AI text than to the author's own prose ($g = -1.43$), while stuffing long negative blocklists into drafting prompts primes attention onto unnatural synonyms (`CE01`).
- Keep **Stage 1 (Generation)** strictly positive: load your scene packet (`replica pack`), 3–5 register-matched raw exemplars, and ideally a 1–2 sentence plain opening seed (`+Snippet`).
- Keep **Stage 2 (Gating)** strictly post-hoc and deterministic (`replica check`): verify privacy redlines, Markdown cleanliness, structural AI shapes, personal zero-hit jargon, and numeric/URL fact parity (`verify-edit`) outside the generation prompt.

### Method 3 — Dual-Brain Personal Critic (Deterministic Mask + Critique Precedent Ledger)
Because an author's own subjective judgment is the only real Golden Standard during cold start (before 50+ same-register edit pairs exist for Stage-3 fine-tuning), Replica externalizes subjective taste into two orthogonal mechanisms:

1. **Deterministic Left Brain (`replica check`, `<50ms`, stdlib-only)**:
   - Runs `privacy.toml`, Track A defects, Track B structural rules (`zh-unprompted-negation`, `zh-narrator-signpost`, `zh-fake-tradeoff`, etc.), `personal-oov-jargon` from your local `lexicon.json`, and `verify-edit` fact parity.
2. **Precedent-Driven Right Brain (`replica critique` + `.replica/critiques.jsonl`)**:
   - Every time you reject a draft span—whether for **substance** (*"commodity boilerplate"* / *"unanchored private accuracy %"*), **structure** (*"tidy wrap-up"*), or **voice** (*"mannered jargon"*)—record it in one line via `replica critique add`.
   - Before showing a draft to you, run `replica critique prompt` and hand the output to an **isolated cold reviewer pass** (separate from the drafting session) that audits the draft strictly against deterministic findings + your own recorded precedents.
   - As you hand-edit real drafts, feed `draft -> final` pairs into `replica learn --from-pairs` (or `--from-git`) so both your deterministic Mask (`replica.toml` / `lexicon.json`) and your precedent bank (`critiques.jsonl`) converge monotonically toward your real voice.

---

## 3. From-Zero User Workflow (10 Minutes to Your Own Mask)

```bash
# 1. Compile your own local corpus (Markdown folder, exported note HTML, or emails) into .replica/
#    Produces voice-card.md, replica.toml, privacy.toml, memory/, and a privacy-safe lexicon.json.
PYTHONPATH=src python3 -m replica quickstart ./my-writing-corpus --out .replica --register email

# 2. Pack minimal scene context before drafting (private blocks stripped automatically)
PYTHONPATH=src python3 -m replica pack .replica --scene email --to "Hiring Lead" --topic "Runtime"

# 3. Gate the candidate draft atomically (privacy + structure + personal 0-hit lexicon + fact parity)
printf '%s' "$DRAFT" | PYTHONPATH=src python3 -m replica check --bundle .replica --scene email --strict --stdin

# 4. Whenever you spot a substance, structure, or voice flaw, record it as a permanent precedent
PYTHONPATH=src python3 -m replica critique add --bundle .replica \
  --scene email --category substance \
  --reason "Do not brag about commodity API retry/OAuth glue that any LLM generates from one prompt." \
  --bad "封装了 429 重试与 OAuth 鉴权"

# 5. Render an isolated Cold Critic audit prompt before sending high-stakes drafts
PYTHONPATH=src python3 -m replica critique prompt draft.txt --bundle .replica --scene email

# 6. After hand-editing 3-10 real drafts, extract recurring deletions and cadence shifts
PYTHONPATH=src python3 -m replica learn --from-pairs ./my-edited-pairs

# 7. Verify your personal rules do not over-flag your own clean writing (<5% FP target)
PYTHONPATH=src python3 -m replica eval --corpus ./my-clean-emails --config .replica/replica.toml --register email
```

---

## 4. Strict Privacy & Portability Guarantee

- `.replica/lexicon.json` stores **only** integer occurrence counts for a universal candidate idiom list—never raw sentences or private notes.
- `.replica/critiques.jsonl` stays strictly inside your local `.replica/` directory (ignored by `.gitignore`).
- No personal corpus, employer secret, or private judgment belongs in the open-source `replica` repository itself.

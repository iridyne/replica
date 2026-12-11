# Dogfooding Post-Mortem Log: Real Failures That Shaped Replica

> **Why this file exists**: Benchmarks and unit tests prove rules don't crash; they do not prove a writing system survives real high-stakes use. Every major architectural boundary in `v0.4.3` came from a concrete failure during strict real-world dogfooding (outbound job outreach, technical posts, direct IM replies, and mining >1,000 real local coding-agent sessions). All examples below are anonymized to preserve privacy while keeping the exact failure modes and engineering fixes intact.

---

## Incident 1 — Mining >1,000 Real Agent Session Logs Returned 100% Garbage on First Try

- **What broke**: Running the initial `replica learn --from-sessions` regex miner against real Claude Code / coding-agent JSONL logs returned **5/5 false positives**:
  - System-injected pseudo-user turns (`<task-notification>`, `Base directory for this skill: ...`) were parsed as human critiques;
  - Engineering tool choices (`"不要用 LibreOffice"`) were extracted as banned prose words (`candidate_extra_banned: ["LibreOffice"]`);
  - Substring collisions (`"压缩包"` / zip archive) tripped the `"压缩"` (make text shorter) prose rule;
  - Voice-dictated Chinese prompts contained heavy ASR disfluencies (`然后的话`, `你这边`, `那个这个`) that would pollute L1 punctuation/cadence baselines if treated like written prose.
- **Root fix** ([`src/replica/learner.py`](../src/replica/learner.py), [`src/replica/media.py`](../src/replica/media.py)):
  1. Strip system pseudo-user injections before scanning and sort session files by `mtime` descending;
  2. Require 2-layer prose-context anchoring (rejecting coding/build/file-export turns) and strict word-boundary quoted term extraction;
  3. Introduce the **Input Medium Trust Matrix** (`media.py`): agent sessions sit at Tier 4 (`weight=0.25`, discounted to `0.15` when `detect_asr_spoken_noise()` fires) and are restricted strictly to **critique intent only** (`allow_l1_cadence=False`, `allow_lexicon=False`), with local filesystem paths auto-redacted to `[LOCAL_PATH]`.
- **Verified outcome**: Re-running over the exact same >1,000 local session files dropped Claude Code false positives from `100%` to **`0`**, and extracted `6/6` genuine human voice/structure critiques (`2` accurately flagged as ASR-noisy and weight-discounted).

---

## Incident 2 — Mixing Hundreds of Informal Notes with ~10 Outbound Emails Polluted Formal Exemplars

- **What broke**: Compiling a mixed corpus (hundreds of exported HTML memos + ~10 real sent emails) with `--register email` produced three simultaneous failures:
  1. **Skew-warning blindness**: `classify_register` sent ~38% of HTML memos lacking diary keywords into `general`, pushing the `notes` ratio below `80%` and silently suppressing `Register-Skew Notice`;
  2. **Cross-register exemplar leak**: An informal memo rant leaked straight into the `email` Voice Card as a `general` exemplar, while a private personal-finance wish memo ranked `#1` in the `notes` card;
  3. **Self-contamination & greeting misclassification**: Older AI-assisted email templates (`期待约一个 30 分钟初聊，祝好！`, numbered colon headers `3. 某某能力：\n...`) were selected as positive exemplars, and plain human `你好，` was lumped together with stiff `您好！拜读` under `pleasantry`.
- **Root fix** ([`src/replica/compiler.py`](../src/replica/compiler.py), [`src/replica/stylometry.py`](../src/replica/stylometry.py), [`src/replica/packer.py`](../src/replica/packer.py)):
  1. Infer medium tier directly from source format (`.html`/memo exports → Tier 3 `informal_notes`; `.eml`/sent outbound → Tier 1 `curated_outbound`) and keep L1/L2/L3 profiling isolated to target-register docs even when `skew_warning=True`;
  2. Add the **Output Scene Casualness Spectrum** (`resume=0.10`, `outreach=0.30`, `email=0.40`, `speech=0.60`, `sms=0.85`, `notes=0.90`) strictly quarantining Tier-3 notes from formal scenes (`outreach` on a pure-notes bundle emits `0` exemplars instead of leaking casual rants);
  3. Split `direct_greeting` (`你好/Hi`) from `stiff_pleasantry` (`您好/拜读/Dear`), discount ASR-noisy memos in exemplar ranking, and filter private-finance & legacy AI-closer templates.

---

## Incident 3 — Adding New Scenes (`outreach` / `resume`) Silently Dropped All `email` Critique Precedents

- **What broke**: Right after adding `outreach` (`0.30`) and `resume` (`0.10`), running `replica pack --scene outreach` on a real working bundle returned **`critique_count: 0`**—silently dropping all previously recorded `scene="email"` redlines! Worse, a newly appended hand-edited gold outreach exemplar at the bottom of `voice-card.md` got bumped out by older `E1–E3` entries under `--shots 3`.
- **Root fix** ([`src/replica/critique.py`](../src/replica/critique.py), [`src/replica/packer.py`](../src/replica/packer.py)):
  - Added an explicit **Critique Scene Inheritance DAG** (`resume ⊂ outreach ⊂ email ⊂ all`, while `sms` stays isolated from formal email rules) and prioritized `scene`/`gold`/`Tier 1` exemplars during packet slicing.

---

## Incident 4 — Bilingual Scoring Bias & Subtle Chinese AI Advisory Tells Missed by `0.00 bits`

- **What broke** (caught during a 4-scene dogfooding sweep across `resume`, English `outreach`, `sms`, and `general` technical posts):
  1. **2.4× English penalty in `replica score`**: Dividing verifiable anchors by raw non-whitespace characters penalized a 120-word English outreach email (`~728` ASCII chars) by ~17 points compared to an equivalent ~300-char Chinese email, while unstripped `收件人/主题 ---` email headers double-counted anchors;
  2. **Missed antithesis variant & AI advisory idioms**: A technical post that passed `check --strict` with `0.00 bits/100c` still triggered immediate human rejection on four exact spans: `不在…而在…` (sibling of `不是…而是…` missed by `_ANTITHESIS_RE`), `更稳的做法`, `红线`, and `管用得多`. Checking the author's own >150k-char note corpus confirmed `管用` = **0 hits**, `更稳的做法` = **0 hits**, and `红线` = **0.13 / 10k chars** (whereas native `有用` appeared 37 times and `直接` appeared 85 times).
- **Root fix** ([`src/replica/linter.py`](../src/replica/linter.py), [`src/replica/information.py`](../src/replica/information.py)):
  - Normalized `score_information_taste` with CJK-equivalent units (`effective_sentence_units`: CJK `1.0`, ASCII `0.42`) and stripped email headers before anchor counting;
  - Extended `_ANTITHESIS_RE` to `不在(?:于)?…而在(?:于)?` and added those AI-advisory phrases to the personalized zero-hit catalog (`DEFAULT_MANNERED_JARGON` + heuristic prior table), re-verified at **`0.0%` structural FP (`0/24`)** on the pre-2022 benchmark suite.

---

## Incident 5 — The Honest Boundary Replica Did *Not* Solve Yet (Voice vs. Substance)

- **What happened**: A rewritten real outreach email passed `replica check --scene outreach --strict` with `0` defects, `0` suggestions, `0.00 bits/100c` surprisal, and `Taste=93.9 / 100`. The author confirmed **the voice/tone layer was finally good enough**—yet still rejected two **substance-level** flaws in 20 seconds:
  1. **Truncated STAR (Open-Loop Discovery)**: Ending a bullet at *"control experiment exposed test-set leakage"* without stating the downstream architectural fix and measured outcome (*"So what?"*);
  2. **Commoditized Framing**: Summarizing a core production framework in one clause while framing an engineering guard so simply that an interviewer could mentally file it under "trivial hallucination lookup".
- **Why we document this instead of hiding it**: Deterministic stylometry and personal log-odds reliably solve **Voice Hygiene, Medium Isolation, Privacy, and Fact Parity** (`v0.4.3`). They do **not** yet measure causal narrative depth (**Substance / STAR closure**), which today lives in human critique precedents (`critiques.jsonl`) and defines our honest next-frontier boundary in [`ROADMAP.md`](../ROADMAP.md).

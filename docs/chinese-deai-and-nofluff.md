# Chinese Anti-AI-Slop & `nofluff` Empirical Synthesis

> Primary-source audit (`2026-12-04`) across Chinese/bilingual anti-slop writing guides and open-source agent skills, distilled into Replica's three-layer writing stack.

---

## 1. Failure Case Study: Why "Keyword-Cleaned" Chinese Still Reads Like AI

After stripping obvious buzzwords (`赋能`, `闭环`, `底座`) and dramatic antitheses (`不是…而是…`), drafts still fail when four deeper habits stay intact:

1. **Single-sentence multi-step pipeline compression (`先…再…看…`)**: Packing input gating, experimental design, and an outcome metric into one 50+ character breath creates uniform clause cadence far denser than natural Chinese prose.
2. **Register clash ("colloquial costume" on coined nominalizations)**: Grafting spoken slang (`拦住`, `拍脑袋`, `省没省掉`) directly onto compressed internal jargon (`规则失载`, `假通过`, `反复纠偏的成本`) sounds neither precise nor natural.
3. **English-style pre-nominal modifier chains (`>15` chars before `的` or stacked `的…的…`)**: Forces readers to buffer a long noun phrase before reaching the head noun.
4. **Summary voice instead of mechanism voice**: Writing from a README overview perspective rather than naming concrete failure modes, objects, and actions.

---

## 2. Verified Chinese De-AI Survey (`2026-12-04`)

| Source | Primary Mechanism | Key Takeaway Adopted in Replica |
|---|---|---|
| [`nofluff.0x01.me`](https://nofluff.0x01.me/) | 2 first-principles tests (**Deletion Test**, **Follow-up Test**) + 7 terse rules | Rejects decorative colloquial/metaphor swaps (Rule 3), unnecessary boundary disclaimers (Rule 1), patching unjustified text instead of deleting it (Rule 4), and short `标签：正文` prose (Rule 7). |
| `larashero3-dotcom/lieflat-less-ai-tone` (via `writing-dna-skill`) | 5.2M-char empirical human-vs-LLM comparison + 11 whitelist rules | Disproves several false tells (sentence-length uniformity, normal long sentences, in-body `首先…其次`); highlights material/numeric density gap (`17.92` vs `6.34` per 1k chars) and 5 measurable translationese structures led by `>15`-char pre-modifiers. |
| `KKKKhazix/human-writing` | Material-first + speaker-position check before drafting, 7-pass revision *after* first draft | Defers strict cleanup checklists until after drafting; explicitly bans "forum costume" fake colloquialisms and abstract noun stacking. |
| `MrGeDiao/shuorenhua` | Minimal-edit fidelity + zero-dependency Python `hard_metrics.py` | Enforces character retention (`>=0.85`), protected numeric/code spans, and verb restoration without compressing distinct actions into generic nouns. |
| `Raymondhou0917/speak-human-tw` | 38 tells + 8 humanization targets + 4 anti-performance guardrails | Allows asymmetric information density (dwell on what matters; skim the rest) while banning performed colloquialisms, performed uncertainty, and forced aphorisms. |
| `LifelongLazyLearner/qu-ai-wei` | Evidence-graded symptom catalog (`CCL 2023/2025`, `ACL/EMNLP 2024`) | Catalogs pre-predicate overload (`主干后置`), weak verb + abstract noun pairs, and collocation drift caused by naive spoken-word substitution. |

---

## 3. Three-Layer Integration Inside Replica

1. **Stage-1 Generative Floor (`nofluff` 2 Tests + 5 Operational Constraints)**: Small context footprint replacing negative wordlists; forces plain action verbs and concrete failure-to-fix explanations before drafting.
2. **Stage-1 Positive Voice Anchors**: Author-specific code-switching ratio, `，`/`。` clause pacing, and 3–6 curated raw excerpts so plain prose preserves individual cadence instead of converging to sterile textbook text.
3. **Stage-2 Deterministic Linter (`src/replica/linter.py`)**: Scans quote/code-masked output with zero LLM calls for objective defects (`Track A`) and high-precision structural slop (`Track B`), now including:
   - `zh-three-step-pipeline`: single-sentence `先…再…看/让/确保/从而` chains `>= 40` non-whitespace chars;
   - `zh-long-pre-modifier`: `>15`-char pre-nominal modifiers or nested `的…的…` chains;
   - `zh-topic-shell-opener`: sentence-initial `对于…来说/而言`, `就…而言`, `在…方面` shells;
   - `zh-colon-label-opener`: `短标签：正文` lines outside standard contact/email metadata headers;
   - Expanded `zh-unprompted-negation` (`与其说…不如说`, `看似…实则`, `表面…实际`).

# Second-Identity Instantiation Architecture (`Replicant` Blueprint)

> **Date**: `2026-12-04` · **Status**: Evidence-first architecture specification (technical scope only)
> **Note (2026-12)**: This is an early design record. The `calendar` / `.ics` scene described below was later removed; current scenes are `sms`, `email`, `outreach`, `resume`, `speech`.
>
> **Core Question**: How do we unify open-source persona distillation, multi-file workspace identity patterns, and deterministic anti-slop engineering so an AI agent rapidly acquires a user's voice, working memory, and strict safety boundaries across concrete outbound actions (SMS/IM, email, calendar coordination, and speeches)?

---

## 1. Primary Sources & Empirical Counter-Examples (`2026-12-04`)

All comparisons below were verified directly against live GitHub repositories, issue trackers, papers, and local reference audits on `2026-12-04`.

| ID | Source | Live Snapshot / Scope | What Works (Adopt) | Observed Failure Mode / Counter-Example (Reject) |
|---|---|---|---|---|
| **S1** | [`notdog1998/yourself-skill`](https://github.com/notdog1998/yourself-skill) (`★3,564`) | Two-part `Self Memory + Persona` skill + WeChat/QQ/social parsers (`tools/wechat_parser.py`, `qq_parser.py`) | Practical ingestion of real chat exports and explicit separation between factual `self.md` memory and stylistic `persona.md`. | README output examples still exhibit unmistakable LLM counseling/antithesis phrasing (`不是父子关系`, dramatic self-analysis), and the repo lacks scene-specific register routers or outbound privacy gates. |
| **S2** | [`titanwings/distilly`](https://github.com/titanwings/distilly) (`★27,015`, formerly `colleague-skill`) | Distilling mental models and communication patterns into reusable Agent Skills | Strong layered cognitive decomposition (Separating worldview/heuristics from raw facts) and cross-agent skill packaging. | Built for static snapshots of third-party roles/colleagues rather than a living user who constantly updates calendar state, relationships, and outbound drafts. |
| **S3** | [`mindverse/Second-Me`](https://github.com/mindverse/Second-Me) (`★15,705`, [`arXiv:2503.08102`](https://arxiv.org/abs/2503.08102)) | Local Hierarchical Memory Modeling (HMM) + Me-Alignment fine-tuning | Clear insight that pure stateless RAG drops long-horizon personal decision rationale. | Repo issue tracker (`#409` silent progress hang, `#411` `torch@1.8.0` dependency CVE, WSL/Ubuntu setup friction) shows heavy local ML/Docker stacks create massive onboarding friction and slow sync with daily updates. |
| **S4** | [`0xranx/OpenContext`](https://github.com/0xranx/OpenContext) (`★1,297`) & Multi-File `SOUL.md` Pattern ([spec/pattern](https://github.com/thedaviddias/souls-directory)) | Decoupled `SOUL.md`, `IDENTITY.md`, `USER.md`, `MEMORY.md` workspace files plugged into Codex/Claude | Portable, inspectable Markdown state that works inside any existing agent runtime without training custom weights or locking into one app. | Storage and file conventions alone lack automatic distillation compilers, scene-specialized context routing, and deterministic verification before sending messages. |
| **S5** | Chinese Anti-AI Stack (`nofluff.0x01.me`, `lieflat-less-ai-tone` `★9,583`, `shuorenhua` `★2,915`, `human-writing` `★4,852`) | Deletion/follow-up tests, 5.2M-char empirical rules, two-stage material-first drafting, fact retention checks | Best-in-class prose hygiene and numeric/URL conservation (`verify-edit`) with low runtime overhead. | Stateless and anonymous: cleans prose effectively, but knows nothing about who the sender is, who the recipient is, what happened last week, or what commitments exist on the user's calendar. |

---

## 2. Structural Gap Diagnosis

Putting **S1–S5** side by side exposes why no single existing tool instantiates a trustworthy personal replica:

1. **Identity clones (`S1`, `S3`) without anti-slop or privacy gates** leak private diary thoughts into formal emails and sound like dramatic AI roleplay in actual conversation.
2. **File-based agent memory (`S4`) without compilers or scene routers** dumps static Markdown into prompts, bloating context and blurring casual chat tone into executive outreach.
3. **Pure humanizers (`S5`) without identity/memory context** produce clean, sterile prose that still forces the user to manually re-explain background, recipient relationship, schedule constraints, and stance on every turn.

---

## 3. Architectural Options Matrix

| Option | Core Design | Strengths | Why Rejected / Verdict |
|---|---|---|---|
| **Option A — Local Weight Fine-Tuning Only** (SFT/LoRA replica like `S3`) | Train custom local model on exported personal logs | Implicit absorption of frequent phrasing | High GPU/dependency barrier, slow adaptation to new projects/calendars, and proven cross-register contamination when private memos outnumber formal writing. **Rejected as default layer.** |
| **Option B — Monolithic `SOUL.md` System Prompt** | Concatenate full bio, memories, and style rules into one prompt | Zero code complexity | Context rot (`ACL 2026` smoothing), cross-tier leakage (private vents exposed in outbound tasks), and register bleed between SMS, speeches, and emails. **Rejected.** |
| **Option C — Executable 4-Layer Personal Replica (`Chosen`)** | Portable `.replica/` identity bundle + deterministic **Scene Compiler** (`sms` / `email` / `speech` / `calendar`) + zero-LLM **Outbound Safety/Anti-Slop Gate** + zero-friction **`learn` diff extractor** | Runs anywhere with Python 3.12+ stdlib; strict privacy isolation; task-specific register precision; works inside Claude Code, Codex, or DeepSeek Harness immediately | **Selected architecture.** Leaves weight fine-tuning strictly as an optional Stage-4 export once paired diff ledgers mature. |

---

## 4. Target Architecture: The 4-Layer Executable Personal Replica

### Layer 1 · Identity & Memory Kernel (`.replica/` Portable Bundle)

Replaces opaque embeddings with explicit, diffable, three-tier Markdown + TOML files (`SOUL.md`-inspired, adapted for strict outbound safety):

```text
.replica/
├── identity.md        # Immutable factual anchors: roles, technical stack, domain stances, red lines
├── voice.md           # L1 cadence, nofluff rules, positive exemplars tagged by register
├── replica.toml       # Per-register L1 limits, extra_banned terms, rule overrides
├── privacy.toml       # Explicit sharing boundaries across tiers (public / work / private)
└── memory/
    ├── projects.md    # Structured project summaries (problem -> mechanism -> verified metrics)
    ├── people.md      # Recipient/relationship profiles (intimacy tier, shared context, form of address)
    └── prefs.toml     # Scheduling rules (work hours, focus blocks, buffer minutes, timezone)
```

**Hard Privacy Invariant**: Every file or section carries a visibility tier (`public`, `work`, `private`). Any outbound context pack defaults to blocking `private` memory unless explicitly overridden for self-reflection mode.

---

### Layer 2 · Scene & Audience Compiler (`replica pack --scene <mode>`)

Before the host agent drafts anything, `replica pack` deterministically assembles the **smallest sufficient context packet** tailored to the action, relationship, and register (implemented via Python stdlib only):

| Scene Mode | Inputs Pulled | Register & Cadence Constraints Compiled into Packet | Real-World Action Target |
|---|---|---|---|
| **`sms`** (IM / WeChat / Text) | Relationship tier from `people.md` + `voice.md` short-turn rules | Clause length `<12` chars; drop formal greetings/closers; match relationship register (`peer` / `family` / `senior`); ban multi-point lists and assistant wrappers | Fast replies that actually read like the user typing on a phone |
| **`email`** (Outreach / Work) | `identity.md` + relevant slice of `projects.md` + `email` exemplars from `voice.md` | Upfront ask in paragraph 1; strict numeric/URL preservation; `email` punctuation thresholds; zero diary markers (`感觉` / `觉得`) | Cold outreach, maintainer replies, client updates |
| **`speech`** (Talk / Video Script / Debrief) | Topic thesis + anchor numbers + `voice.md` rhythm cues | Thesis upfront; spoken breath cadence (short main clauses before subordinate details); pause markers instead of stacked pre-modifiers or parenthetical asides | Technical demos, standups, sharing talks, founder updates |
| **`calendar`** (Schedule & Pre-Meeting Brief) | Stdlib `.ics` (iCalendar) parser + `prefs.toml` + matched participant in `people.md` | Deterministic free/busy slot calculation, deep-work buffer checks, conflict detection, plus concise participant/topic context for drafts (`Reschedule SMS` / `Meeting Brief`) | Conflict triage, polite rescheduling replies, 60-second pre-call briefs |

*(Hypothesis — requires empirical calibration in P2: keeping scene packets under ~1,200 tokens with 2–3 scene-matched exemplars yields higher blind human-likeness and factual accuracy than dumping the full `.replica/` directory.)*

---

### Layer 3 · Deterministic Outbound Safety & Hygiene Gate

Every draft produced by the host agent passes zero-LLM verification before leaving the workspace:

1. **Structural & Slop Linter (`replica lint --scene <mode>`)**: Enforces scene-appropriate punctuation ceilings, flags three-step compressed pipelines, overlong pre-nominal modifiers, unprompted antitheses, and chatbot wrappers.
2. **Factual & Commitment Guard (`verify-edit`)**: Confirms numbers, dates, times, URLs, and code identifiers match approved source facts (critical for calendar proposals and technical claims).
3. **Privacy Leak Gate (`privacy-gate`, planned)**: Scans candidate outbound text against `private`-tier forbidden tokens, internal codenames, and restricted regexes declared in `privacy.toml`, failing closed (`exit 1`) on any hit.

---

### Layer 4 · Zero-Friction Diff Evolution (`replica learn`)

Manual `observe record-original` / `record-final` CLI bookkeeping creates too much friction (`hypothesis` confirmed by dogfooding review: manual two-step logging stalls the data flywheel). Replace manual logging with automated ingestion:

- **Pair / Folder Diffing (`replica learn --from-pairs <dir>`)**: Scans pairs of `*.draft.md` / `*.final.md` (or sequential saved revisions).
- **Git History Diffing (`replica learn --from-git <repo>`)**: Extracts real human edits across commits touching outgoing messages, posts, or scripts.
- **Pattern Clustering (`diff-to-rules`)**: Surfaces recurring deletions (words/phrases the user repeatedly deletes), recurring punctuation/length adjustments, and newly preserved turns, emitting reviewable candidate patches to `voice.md` and `replica.toml`.

---

## 5. Phased Realization Plan (P1–P4)

| Phase | Concrete Engineering Deliverable | Verification / Falsifier Gate |
|---|---|---|
| **P1 — Multi-Doc Hygiene + `.replica/` Kernel & `pack`** | Fix `compiler.py` parent-child chunk overlap; add `init --bundle` scaffolding for `.replica/` (`identity.md`, `voice.md`, `privacy.toml`, `memory/`); implement stdlib `.ics` parser + `replica pack --scene sms\|email\|speech\|calendar`. | Unit tests verify zero parent-child duplicate exemplars, valid `.ics` conflict/slot computation, and strict `private`-tier exclusion in `pack` output. |
| **P2 — Outbound Privacy Gate + Scene Linter Presets** | Extend `REGISTER_L1_LIMITS` with `sms` and `speech` presets; implement `privacy-gate` scanning outbound drafts against `privacy.toml`; build an anonymized benchmark pack measuring false-positive rate across real human prose (`< 5%` gate). | Benchmark harness passes `< 5%` false positives on human corpus while catching injected privacy leaks, date drift, and `sms`/`speech` register violations. |
| **P3 — Zero-Friction `replica learn` + Open Blind Benchmark** | Implement `replica learn` (directory pair + local `git diff` extractor) generating candidate `replica.toml` / `voice.md` updates; run blind A/B evaluation across raw LLM vs. generic humanizer vs. 4-layer Replica across `sms`, `email`, `speech`, and `calendar` prompts. | Blind eval demonstrates higher "sounds like author + zero fabricated context" win rate over baselines across >=3 authors and >=4 scenes. |
| **P4 — Universal Agent Integration** | Expose `.replica/` compiler, `pack`, and `lint` cleanly via `skills/replica/SKILL.md` so any host agent (Claude Code, Codex, DeepSeek Harness) operates the full 4-layer workflow automatically without manual command memorization. | Single natural-language request ("reply to this email / check Friday conflicts") executes `pack -> draft -> gate` cleanly end-to-end. |

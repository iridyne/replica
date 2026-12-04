# Voice DNA Literature & Google Distillation Survey

**Scope & Provenance Policy:** Every primary claim below is separated into:
- **[Primary-Source Verified]**: Title, authors, submission/revision dates, venue comments, URLs, datasets, and quantitative figures directly observed in fetched arXiv abstract/HTML pages, ACL Anthology pages, or official Google Workspace Updates blog posts.
- **[Secondary / Search Summary]**: Facts observed only via search-index summaries where the destination page was not directly readable as static HTML (e.g., JS-rendered Google Research blog date).
- **[Negative Check]**: Explicit verification that no public primary technical paper or distillation recipe exists for a queried system.

---

## 1. Google Distillation Methods Relevant to Tone/Style & Reasoning Imitation

### 1.1 Generalized Knowledge Distillation (GKD) / On-Policy Distillation
- **Citation [Primary-Source Verified]:** Rishabh Agarwal, Nino Vieillard, Yongchao Zhou, Piotr Stanczyk, Sabela Ramos, Matthieu Geist, Olivier Bachem (Google DeepMind; Mila; University of Toronto). *"On-Policy Distillation of Language Models: Learning from Self-Generated Mistakes"*. ICLR 2024. Submitted 23 Jun 2023 (v1), revised 17 Jan 2024 (v3).
- **URL:** <https://arxiv.org/abs/2306.13649> (HTML: <https://arxiv.org/html/2306.13649>)
- **Core Mechanism:**
  - Standard off-policy KD (fixed human references or teacher-generated `SeqKD` outputs) causes **train–inference distribution mismatch** in auto-regressive generation: early student token mistakes push the trajectory into states unseen during training, compounding errors.
  - **GKD** draws on on-policy imitation learning: the student rolls out its own auto-regressive sequences ($\lambda = 1$ pure on-policy, $\lambda = 0.5$ mixed, vs $\lambda = 0$ supervised) and receives token-level logit supervision from the teacher on those student-visited prefixes.
  - Supports generalized divergences $\mathcal{D}$ beyond forward KL—specifically **reverse KL** and **generalized Jensen–Shannon divergence $\mathrm{JSD}(\beta)$** ($\beta \in \{0.1, 0.5, 0.9\}$)—to handle **student–teacher capacity mismatch**, and integrates cleanly with RL fine-tuning (RLHF) via sequence-level rewards.
- **Models & Datasets [Primary-Source Verified]:**
  - Teacher: fine-tuned T5-XL ($\sim$3B). Students: T5-small (77M, $38\times$ smaller), T5-base (250M, $12\times$), T5-large (800M, $3.8\times$).
  - Tasks/Datasets: Abstractive summarization (**XSum**, ROUGE-2), machine translation (**WMT14 en-de**, BLEU; T5-XL teacher BLEU = 28), arithmetic reasoning (**GSM8K** with 4-shot CoT), task-agnostic instruction tuning (**FLAN**, evaluated held-out on **MMLU** & **BBH**; FLAN T5-XL 52.4% MMLU / 41% BBH vs T5-large 35.6% / 31.25%).
- **Quantitative Takeaways [Primary-Source Verified]:**
  - On XSum, on-policy GKD on a **5% (10K) unlabeled/no-ground-truth subsample** outperformed Supervised KD and ImitKD trained on **100% of XSum with ground-truth summaries**.
  - GKD surpassed few-shot 540B PaLM on XSum using a **$7000\times$ smaller** T5 student.
  - **Divergence vs Diversity Trade-off (Figure 4 / Appendix A.7):** Moving from mode-covering **forward KL** toward mode-seeking **reverse KL** via $\mathrm{JSD}(\beta)$ improves generation quality at higher sampling temperatures ($\gamma = 1$) while **decreasing output diversity** (higher Self-BLEU).
- **Relevance to Personal Voice / Style:** Explains why static token-level SFT on user texts struggles at inference (distribution shift + mode-averaging into bland "AI-ese") and motivates **on-policy self-distillation** (adopted directly by `MIRROR`, §2.6) and mode-seeking divergences when matching an idiosyncratic voice without collapsing into generic phrasing.

### 1.2 Distilling Step-by-Step
- **Citation [Primary-Source Verified]:** Cheng-Yu Hsieh, Chun-Liang Li, Chih-Kuan Yeh, Hootan Nakhost, Yasuhisa Fujii, Alexander Ratner, Ranjay Krishna, Chen-Yu Lee, Tomas Pfister (University of Washington, Google Cloud AI Research, Google Research). *"Distilling Step-by-Step! Outperforming Larger Language Models with Less Training Data and Smaller Model Sizes"*. Findings of ACL 2023. Submitted 3 May 2023 (v1), revised 5 Jul 2023 (v2).
- **URLs:**
  - arXiv: <https://arxiv.org/abs/2305.02301> (HTML: <https://arxiv.org/html/2305.02301>)
  - Code: <https://github.com/google-research/distilling-step-by-step>
  - Google Research Blog [Secondary / Search Summary]: <https://research.google/blog/distilling-step-by-step-outperforming-larger-language-models-with-less-training-data/> (indexed as 21 Sep 2023; page shell returned empty static title on direct curl).
- **Core Mechanism:**
  - Two-step multi-task framework: (1) elicit natural-language **rationales** from a teacher LLM (540B PaLM via CoT prompting) alongside task labels on unlabeled inputs; (2) train a small downstream model in a **multi-task** setup to jointly predict both the label and the supporting rationale (rather than label-only distillation or single-task joint prediction).
- **Models & Datasets [Primary-Source Verified]:**
  - Teacher: 540B PaLM. Students: T5-Base (220M), T5-Large (770M), T5-XXL (11B).
  - Datasets (4 benchmarks, 3 tasks): **e-SNLI** and **ANLI** (NLI), **CQA** (commonsense QA), **SVAMP** (arithmetic word problems, augmented with unlabeled **ASDiv**).
- **Quantitative Takeaways [Primary-Source Verified]:**
  - **Data reduction vs standard finetuning (220M T5-Base):** Outperforms 100%-data standard finetuning using only **12.5%** of e-SNLI, and achieves **75% (ANLI)**, **25% (CQA)**, and **20% (SVAMP)** reductions in required training examples.
  - **Model-size & data simultaneous reduction:** 770M T5-Large outperforms 540B PaLM few-shot CoT using **80%** of data (standard finetuning at 100% fails to match). On e-SNLI, a **220M T5 ($>2000\times$ smaller)** beats 540B PaLM CoT using **0.1%** of the labeled dataset; on ANLI/CQA unlabeled setups, **$45\times$ smaller** models beat Few-shot CoT (over $700\times$ smaller on labeled ANLI).
- **Relevance to Personal Voice / Style:** Demonstrates the general principle of **intermediate-rationale extraction**—instead of distilling only raw input→output pairs from a small personal corpus, extracting explicit intermediate **stylistic rationales / rhetorical cues** (why a user chose a specific sentence break, lexical register, or anti-AI phrasing) can act as a high-leverage supervision signal for either prompt-based voice schemas or small-model tuning.

### 1.3 Google "Help Me Write" & Gemma Distillation — Public Technical Evidence Check
- **Gmail "Help Me Write" Tone & Style Personalization [Primary-Source Verified — Product Blog, NOT Technical Paper]:**
  - URL: <https://workspaceupdates.googleblog.com/2026/05/improvements-to-help-me-write-in-gmail.html> (extended rollout started **May 5, 2026**).
  - Disclosed capabilities: (1) *Topic contextualization* (connects to Google Drive and Gmail based on prompt); (2) *Tone and style personalization* ("create personalized email drafts that match the tone and style of your previously written emails").
  - **Architectural disclosure status [Negative Check]:** The post is a Workspace product announcement; it does **not** disclose whether personalization uses long-context retrieval/in-context exemplars, extracted user style profiles, or per-user parameter adapters/distillation.
- **Gemma 2 Distillation [Primary-Source Verified]:**
  - Gemma Team, Google DeepMind. *"Gemma 2: Improving Open Language Models at a Practical Size"* (`arXiv:2408.00118`, submitted 31 Jul 2024, revised 2 Oct 2024; <https://arxiv.org/abs/2408.00118>).
  - Abstract confirms **2B and 9B** Gemma 2 models are trained via **knowledge distillation** (Hinton et al., 2015) from a larger teacher instead of standard next-token prediction, yielding competitive alternatives to models $2\text{–}3\times$ larger. *(Note: search summaries cited ~67.7 vs ~60.3 2B ablation numbers from the full PDF/report; not directly opened in HTML here, marked [Secondary / Search Summary].)*
- **Gemma / Help Me Write Style-Distillation Paper Check [Negative Check]:** Web search across `research.google`, `deepmind.google`, `developers.googleblog.com`, and arXiv found **no public Google technical paper or engineering blog specifically on Gemma style/tone distillation** for individual user voices.

---

## 2. 2025–2026 Personal Writing Style & Voice Imitation Literature

### 2.1 *Catch Me If You Can? Not Yet: LLMs Still Struggle to Imitate the Implicit Writing Styles of Everyday Authors*
- **Citation [Primary-Source Verified]:** Zhengxiang Wang, Nafis Irtiza Tripto, Solha Park, Zhenzhen Li, Jiawei Zhou. *Findings of ACL: EMNLP 2025*, pp. 10040–10055. arXiv submitted 18 Sep 2025.
- **URLs:** <https://arxiv.org/abs/2509.14543> | <https://aclanthology.org/2025.findings-emnlp.532/> | Code: <https://github.com/jaaack-wang/llms-implicit-writing-styles-imitation>
- **Setup, Models & Datasets [Primary-Source Verified]:**
  - Evaluates **in-context learning (ICL) from 5 randomly sampled author texts + content summary** (zero-shot baseline on 4 models), >40,000 generations per model across **400 authors** in 4 datasets:
    - **Enron** (Emails: 150 authors, 3,884 test samples, avg len 309)
    - **Blog** (Blogs: 100 authors, 25,224 samples, avg len 319)
    - **CCAT50** (News: 50 authors, 2,500 samples, avg len 584)
    - **Reddit** (Forums: 100 authors, 8,451 samples, avg len 333)
  - Models: GPT-4o, GPT-4o-mini, Gemini-2.0-Flash, Gemma-3-27B, DeepSeek-V3 (671B/37B active), Llama-4-Maverick (400B/17B active) at temperature 0.
  - Ensemble metrics: Authorship Attribution (AA top-5), Authorship Verification (AV top-1), LIWC + WritePrints Mahalanobis distance (`% Style Acc.`), and AI Detection (`% Human` via GPTZero).
- **Quantitative Takeaways [Primary-Source Verified]:**
  - **Structured vs Informal Genre Gap (Table 2 & Table 3):**
    - *Structured (CCAT50 / Enron):* 5-shot AV accuracy reaches **94.68%–97.46%** (CCAT50) and **95.65%–96.64%** (Enron); top-5 AA is 86.64%–93.30% (CCAT50) and 56.45%–62.38% (Enron).
    - *Informal/Idiosyncratic (Reddit / Blog):* 5-shot AV drops sharply to **49.97%–65.88%** (Reddit) and **16.72%–21.25%** (Blog); top-5 AA is 26.30%–35.59% (Reddit) and 38.47%–44.34% (Blog).
  - **AI Detection (`% Human`, GPTZero, §5.4):** Across models and settings, texts classified as human-written are **always below 55% and often <20%** (vs 99.2%–100% on real human test texts in Table 1). GPT-4o/4o-mini score near-zero `% Human` (likely detector bias), while Gemini-2.0-Flash/Gemma-3-27B score higher on Enron/CCAT50.
  - **Prompt Engineering Ablations (Table 6, §6.2):**
    - `+Sim ctrl` (selecting content-similar exemplars) **hurts** attribution across Enron/Reddit/Blog (e.g., Enron AV 95.44%→81.28%, AA 69.33%→36.00%; Blog AV 19.40%→10.33%, AA 43.93%→22.13%)—narrow topical clustering shrinks stylistic diversity.
    - `+Len ctrl` modestly helps AA/AV on some sets (CCAT50/Reddit) but **lowers** explicit `% Style Acc.` (Enron 72.11%→61.22%, Blog 82.67%→68.60%).
    - `+Snippet` (seeding with first 50 words or 20% of target text, evaluating only continuation) gives the **largest boost in `% Human`** (CCAT50 8.50%→15.50%, Enron 36.83%→46.50%, Reddit 10.90%→22.10%, Blog 9.00%→21.70%).
    - Adding more than ~5 exemplars yields **very little gain** across all four metrics.

### 2.2 *How Well Do LLMs Imitate Human Writing Style?*
- **Citation [Primary-Source Verified]:** Rebira Jemama, Rajesh Kumar (Lewisburg Area High School; Bucknell University). Accepted at IEEE UEMCON 2025. arXiv submitted 29 Sep 2025.
- **URL:** <https://arxiv.org/abs/2509.24930> (HTML: <https://arxiv.org/html/2509.24930>; Code: <https://github.com/rajeshjnu2006/writing-style-uemcon2025>)
- **Setup, Models & Datasets [Primary-Source Verified]:**
  - Training-free authorship verifier combining **TF-IDF character $n$-grams** + **`all-MiniLM-L6-v2` embeddings** via empirical distance distributions (97.5% same-domain accuracy / 0.997 ROC AUC on **IvyPanda** [94,942 filtered essays, mean 1,561 words]; 94.5% cross-domain accuracy / 0.981 AUC on **EssayForum** [7,711 items]; 91.8% training time reduction, 59% memory reduction).
  - Evaluates 5 LLMs (**Mixtral 8x7B, Qwen 2.5 14B, Qwen 2.5 32B, Llama-3.3-70B, Llama-4-Scout-17B**) under 4 prompting conditions: **zero-shot, one-shot, few-shot, text completion**.
- **Quantitative Takeaways [Primary-Source Verified]:**
  - **Prompting Strategy $\gg$ Model Size (Table III):**
    - *Zero-shot (statistical style summaries in prompt):* **Universal failure (<7% accuracy)** across all 5 models (3.1%–6.9%), with verifier confidence >95% against match.
    - *One-shot:* Jumps to **67.6%–94.7%**, with Qwen 2.5 14B (94.7%) outperforming larger Llama-3.3-70B (78.2%) and Qwen 2.5 32B (89.9%).
    - *Few-shot:* **91%–100%** (up to **23.5×** higher than zero-shot; Qwen 2.5 14B hits 100%).
    - *Text completion:* **96.9%–100%**, with 4/5 models reaching $\ge 99.9\%$.
  - **Perplexity Collapse / Separability of Style & Detectability (§IV-D & Table IV):**
    - Human IvyPanda essays average perplexity **29.5**; matched LLM generations average **16.07** in §IV-D (15.2 reported in abstract).
    - At perplexity threshold $\le 20$, **~90% of AI outputs** fall below vs only **15% of human essays**—proving surface style fidelity does **not** eliminate statistical predictability.

### 2.3 *Can You Make It Sound Like You? Post-Editing LLM-Generated Text for Personal Style*
- **Citation [Primary-Source Verified]:** Connor Baumler, Calvin Bao, Huy Nghiem, Xinchen Yang, Marine Carpuat, Hal Daumé III (University of Maryland). *Proceedings of ACL 2026 (Long Papers)*, pp. 43867–43895. arXiv submitted 27 Apr 2026.
- **URLs:** <https://aclanthology.org/2026.acl-long.2030/> | <https://arxiv.org/abs/2604.24444> (HTML: <https://arxiv.org/html/2604.24444>)
- **Setup & Metrics [Primary-Source Verified]:**
  - Pre-registered online user study ($n = 81$ analyzed out of 100 recruited) comparing unassisted control writing vs human **post-editing of `GPT-o4-mini` drafts** on personal-style writing tasks.
  - Style measured via **LUAR** style-embedding cosine similarity + **Pangram** AI-detector scores; significance tested via permutation tests (Hedges' $g$).
- **Quantitative Takeaways [Primary-Source Verified]:**
  - **Partial movement, persistent LLM anchor (§6.1):** Post-editing increases similarity to unassisted control ($p=.0002, g=0.55$) and decreases similarity to raw LLM drafts ($p=.0002, g=-0.41$; Pangram $g=-0.45$). However, **post-edited text remains significantly closer to raw LLM text than to the author's own unassisted control text** ($p=.0002, g=-1.43$, 95% CI $[-1.55, -1.32]$).
  - **Stylistic Homogenization (§6.2):** Cross-participant similarity among post-edited texts is far higher than among unassisted human texts ($p=.0002, g=1.42$, CI $[1.33, 1.51]$), though lower than raw LLM text ($g=-0.69$).
  - **The "Authenticity Gap" (§6.3):** Perceived stylistic authenticity correlates **weakly** with LUAR-measured similarity ($r = 0.244 \pm 0.076, p<.0001$), and users rate their post-edited text as **no less authentic than unassisted control writing** ($p=.9062, g=0.01$, CI $[-0.17, 0.19]$)—meaning human writers routinely overestimate how much AI voice they have scrubbed out.
  - **What actually recovers voice (§6.4):** Successful edits often restore **nonstandard punctuation habits and culturally/regionally specific idioms**, which standard LLM editing strips away.

### 2.4 *Small Is Enough: Per-User Style Rewriting of AI-Edited Text via LoRA Adapters* (`InMyStyle`)
- **Citation [Primary-Source Verified]:** Antorweep Chakravorty (University of Stavanger). Accepted at *CIIS 2026* (Oct 2026, Osaka; ACM ICPS). arXiv submitted 31 Jul 2026 (v1), revised 25 Sep 2026 (v2).
- **URL:** <https://arxiv.org/abs/2607.29238> (HTML: <https://arxiv.org/html/2607.29238>)
- **Setup, Models & Dataset [Primary-Source Verified]:**
  - Single-user case study on 36 scientific papers (2012–2025) by one author $\rightarrow$ **487 filtered prose paragraphs** $\rightarrow$ 3 local helper LLMs generate synthetic "AI-shadow" inputs $\rightarrow$ **1,461 pairs** (train: 414 paragraphs / 1,242 pairs; eval: 73 paragraphs / 219 pairs).
  - Backbones: **Qwen2.5 0.5B, 1.5B, 3B, 7B**. Shared LoRA recipe: **rank 8, scaling 16, dropout 0.05, all linear layers, 3 epochs**.
- **Quantitative Takeaways [Primary-Source Verified]:**
  - **Size Plateau (Table 2):** Composite score $Q \in [0,1]$ is flat across $14\times$ scale from 0.5B to 7B: **$Q = 0.689\text{–}0.695$**.
  - **De-AI-ification vs True Style Recovery (§5.1–5.2):** High semantic preservation ($C=0.92\text{–}0.94$) and moderate AI-tell reduction ($R=0.45\text{–}0.55$), **yet authorship probability stays near the decision boundary (`A = 0.51–0.53`) and stylometric delta is near zero (`S = -0.004 to 0.002`)**.
  - Secondary LLM-judge evaluation (Table 4): pooled perceived AI-ness drops **22%** from helper AI shadows (`6.85`) to InMyStyle (`5.34`, vs human `3.47`).
  - **Explicit Limitations (§6):** Single user only; synthetic helper inputs; **no unadapted base-model baseline and no few-shot prompt-only baseline**.

### 2.5 *Style over Substance: Distilled Language Models Reason Via Stylistic Replication*
- **Citation [Primary-Source Verified]:** Philip Lippmann, Jie Yang (Delft University of Technology). *COLM 2025*. arXiv submitted 2 Apr 2025 (v1), revised 15 Jul 2025 (v3).
- **URL:** <https://arxiv.org/abs/2504.01738> (HTML: <https://arxiv.org/html/2504.01738>)
- **Quantitative Takeaways [Primary-Source Verified]:**
  - Distilling DeepSeek-R1 structural/metacognitive pivot style (`ST-HC`) recovers nearly the full benchmark gain of true emergent R1 traces (`ST`) on Llama 3.2 3B (`64.2` vs `68.4` MATH500), Ministral 8B (`77.0` vs `78.2`), and Qwen2.5 32B (`83.4` vs `89.0`).
  - Even synthetic traces with **wrong final answers (`ST-HC-W`)** still beat Base and trace-free `ST-NT` on MATH500 (`48.2` vs `40.6 / 36.4` on 3B).
- **Relevance to Personal Voice / Style:** **Stylistic mimicry is easily decoupled from factual substance**—a model can adopt convincing structure and personal pivots while hallucinating unless factual invariants are guarded separately.

### 2.6 *MIRROR: From Imitation to Internalization in LLM Personalization*
- **Citation [Primary-Source Verified]:** Huayi Lai, Jicheng Yang, Min Yi, Chong Meng (Baidu Inc.). Submitted 7 Oct 2026 (36 pages).
- **URL:** <https://arxiv.org/abs/2610.09795> (HTML: <https://arxiv.org/html/2610.09795>)
- **Core Mechanism & Quantitative Takeaways [Primary-Source Verified]:**
  - Single model acts as both reference-revealed self-teacher $c_{\mathrm{T}}=(h,x,y)$ and deployable self-student $c_{\mathrm{S}}=(h,x)$, minimizing on-policy $\mathrm{JSD}_{0.5}(p_t^{\mathrm{T}} \| p_t^{\mathrm{S}})$ via LoRA on **Qwen3-1.7B / 4B**. **`MIRROR-F`** adds grounded focal NLL anchoring ($\alpha=0.5$) over factual tokens grounded in $c_{\mathrm{S}}$.
  - On Qwen3-1.7B Abstract Generation, SFT, PerCE, and NextQuill **degrade below Base** on Content & Style judge (`6.808 / 6.365 / 6.708` vs Base `7.523`), whereas `MIRROR-F` reaches **`7.620`** (`7.832` on 4B vs SFT `7.042` and Base `7.724`) and prevents OOD catastrophic forgetting on held-out Amazon/Music benchmarks (§4.2).

---

## 3. Cross-Cutting Failure Modes

| Failure Mode | Primary Evidence | Symptom | Design Consequence |
|---|---|---|---|
| **Zero-Shot Summary Collapse** | `2509.24930` | Descriptive/statistical style prompts alone achieve only **3.1%–6.9%** verification accuracy. | Pair concise rules with real `80–300`-char exemplars. |
| **Perplexity Collapse** | `2509.24930` | Even at 99.9% style accuracy, LLM outputs average perplexity **15.2–16.1** vs human **29.5**. | Pair Stage-1 generation with Stage-2 anti-cliché gating. |
| **Post-Editing Authenticity Gap** | `2604.24444` | Post-edited drafts stay closer to raw LLM (`g=-1.43`), yet authors rate them equally authentic (`r=0.244`). | Do not rely solely on self-perception; use sealed holdouts + L1 metrics. |
| **Topic-Cluster Collapse** | `2509.14543` | `+Sim ctrl` topically similar shots drop Enron AA `69.3% -> 36.0%`. | Sample **stylistically diverse** exemplars + snippet seeding. |
| **SFT Over-Memorization & LoRA Plateau** | `2607.29238`, `2610.09795`, `2306.13649` | `InMyStyle` plateaus at `A=0.51–0.53`; naive SFT drops below Base and suffers OOD forgetting. | Default to Zero-Training Prompt/Exemplar; only consider `MIRROR-F` LoRA once target-register samples reach `>=20–50`. |

---

## 4. Architecture Decision Matrix: Small Skewed Personal Corpus (~500 Informal Notes + <10 External Samples)

| Dimension | Zero-Training Prompt / Exemplar Distillation (Voice-DNA + Diverse Shots + Stage-2 Gate) | Per-User Style LoRA (`InMyStyle`/`OPPU` SFT vs `MIRROR-F` On-Policy) |
|---|---|---|
| **Fit to Skewed Corpus** | **High.** Registers split cleanly: extract structural Voice-DNA from informal notes while anchoring formal outputs on curated external shots (`2509.24930`). | **Poor for Naive SFT; Conditional for `MIRROR-F`.** `~500` informal notes vs `<10` formal samples causes severe diary leakage into formal drafts. |
| **Style & Substance Safety** | **Zero catastrophic forgetting.** Keeps frontier reasoning intact while deterministic gates enforce numeric/URL parity. | Naive SFT hurts OOD & quality (`2610.09795` Table 2); only `MIRROR-F` preserves grounded tokens, still bound to a small (`1.7B–4B`) local backbone. |
| **Engineering Maintenance** | **Minimal & model-agnostic.** Instant updates when upgrading frontier/local backbones; human-auditable rules. | **High overhead.** Requires synthetic pairs/on-policy rollouts and retraining per backbone update. |
| **Role in Replica** | **Primary Stage-1 Architecture.** | **Optional Stage-2 Post-Rewriter** only after `>=20–50` curated target-register samples exist and pass blind holdout lift tests against Stage-1 prompting. |

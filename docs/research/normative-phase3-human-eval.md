# 第三阶段实测：作者本人 10+10 盲测结果与「Layer 0 语病/机翻盲区」发现

> 记录日期：2026-12-14
> 训练集选票与作者重写：[`benchmarks/phase3_human_train_labels.json`](../../benchmarks/phase3_human_train_labels.json)
> 封存前冻结规则：[`benchmarks/phase3_compiled_user_principles.json`](../../benchmarks/phase3_compiled_user_principles.json)
> 封存集选票与批注：[`benchmarks/phase3_human_holdout_labels.json`](../../benchmarks/phase3_human_holdout_labels.json)
> 复现命令：`PYTHONPATH=src python3 -m replica induce evaluate --principles benchmarks/phase3_compiled_user_principles.json --holdout benchmarks/phase3_sealed_holdout_10.json --labels benchmarks/phase3_human_holdout_labels.json`

## 一、封存集实测结果（未通过预设门禁，照实记录）

- **门禁要求**：严格准确率 `≥ 80%` 且 Cohen's `κ ≥ 0.60`。
- **实测得分**：**`6 / 10 = 60.0%`**（6 对 · 3 错 · 1 平，`κ = 0.2857`，双侧符号检验 `p = 0.5078`）→ **`FAIL`**。
- **意外收获**：作者在 `T01–T10` 上的真实选择与单测里的「AI 假想资深工程师人设」在 **10 题中有 8 题相反**，直接证伪了靠模型脑补作者品味的路线。

## 二、哪些偏好成功跨文体复现（6 题判对）

1. **README 拒绝自我贬低式免责声明（`T07=1, T08=1` → `S07=1, S08=2`，中英 4/4 全一致）**：作者明确指出正常人不会在 README 开头写「明确边界：规则判断不了……」「Limitations: this checker cannot...」，而偏好直接把工具能力和链路讲清楚。
2. **简历偏好自然动宾叙述而非强造「模块名：」短标签（`T03=2` → `S03=1`）**。
3. **英文简历偏好主动动词开头而非产品说明书式腔调（`T05=2` → `S06=1`）**。
4. **倾向直接陈述已落地的动作与完整因果收尾（`T04=2` → `S05=2`）**。

## 三、3 题判错暴露的底层根因：缺失「Layer 0 语法通顺与反机翻层」

1. **`S01`（语法完整度压倒单字禁词表）**：`S01 [2]` 含有「沉淀」「收口」，作者仍选了 `[2]`，因为 `[1]` 存在「排查出 ClickHouse 物化视图高频小批次写入导致合并积压」的宾语残缺语病（缺「……的问题」）与口语化衔接。当句子本身语法别扭时，躲开禁词救不了可读性。
2. **`S03` 作者批注直指合成语料的语病与机翻腔**：
   - **英文硬译造词（Calque）**：「`Terraform plan 差异评论`」（把英文 `diff comments` 硬翻成中文里不存在的词，正常表达应为「自动把变更对比贴到评论区」）；
   - **半截内部黑话缺闭环**：「`人工确认卡点`」（既生硬又没交代确认之后发生什么，应写清「经人工确认后才放行执行」）；
   - **主谓搭配语病**：「`防误删生产 RDS 实例的提案已试运行 3 周`」（**提案**是文档，只能提出或获批，不能**试运行**；能试运行的是拦截机制或审批流程）。
3. **`T02 / S02`（生造书面词污染训练信号）**：`T02` 两版均含「交卷契约 / 一页结论 / 证据底稿」等不自然造词，迫使作者自行重写（保留了「假说」与「据此提出」，删掉「契约 / 一页 / 底稿」），导致机械特征把 `P_PRESERVE_EPISTEMIC_SCOPE` 极性学反并在 `S02` 判错。
4. **`T09 / S09`（提问分寸不是 `#1234` 正则能代替的）**：`S09 [2]` 问业务方向与远程作息自然得体（作者选 `[2]`），而 `T09 [2]` 在陌生首封邮件第三句直接追问月薪预算与结算方式偏突兀（作者选 `[1]`）；只数 `#编号` 的浅层特征无法区分提问分寸。

## 四、架构修正方向：引入 Karpathy「80% ASD-STE100」+ 中文零语病底座（Layer 0）

对照航空技术写作规范 **ASD-STE100** 与 Karpathy 的 **`80% of the way to ASD-STE100`** 折中原则：
- **在「像不像我（Is-It-Me）」和「够不够好（Is-It-Good）」底下，必须先垫一层 `Layer 0：无语病与反机翻可读性（80% ASD-STE100）`**：
  1. **一句一事、短分句（≤ 20 英文词 / ≤ 25 中文字）**：禁止把多个动作压扁成四五个名词连缀；
  2. **主动语态与主谓宾严格配位**：谁（主语）对什么具体对象（宾语）做了什么动作（具体动词）——检查「介词 `针对…` 缺宾语中心词」「并列成分词性错位」「主谓搭配不当（如『提案试运行』）」；
  3. **一义一词、反英文硬译（Anti-Calque）**：拦截 `diff comments → 差异评论`、`API contract → API 契约`、`handoff contract → 交卷契约`、`evidence ledger → 证据底稿` 等直译外壳词，用日常工程白话直述；
  4. **保留 20% 弹性（不套死 900 词表，保留必要前提与因果条件）**：如实保留「在盲测中发现」「使得假阳性压至 5.6%」等推理前提与动作后果闭环。

## 五、审后工程落地记录（Post-Audit Layer 0 Remediation · `v0.5.0`）

1. **Stage-1 生成约束与语料入库防污染门禁（`packer.py` / `compiler.py` / `learner.py`）**：
   - `pack_scene`（含 `--compact`）与 `voice-card.md` 已内置 `80% ASD-STE100` 结构底线与中文反语病/反直译造词约束；
   - `ingest_gold_exemplar` 新增默认开启的语料防自污染质量门禁（拦截带 `Layer 0` 语病、生造机翻词或严重 AI 套话簇的污染稿入库），`compile_personal_lexicon` 自动隔离混入语料目录的未编辑 AI 废稿，避免冲掉 `zero_hit_terms`；
   - `learn --from-sessions` 扩展支持自动挖掘会话中的「语病 / 机翻 / 翻译腔 / 生造词 / 主谓搭配 / 缺宾语」人工纠偏回合。
2. **Stage-2 确定性检查器与对照改稿审计（`linter.py` / `normative.py` / `induce.py` / `replica_hook.py`）**：
   - 新增 6 条 `Layer 0` 规则（`zh-dangling-preposition-clause`、`zh-subject-verb-mismatch`、`zh-translationese-calque`、`zh-self-deprecating-disclaimer`、`en-ai-antithesis`、`en-ste-hollow-verb`），在 55 份 2022 年前人类开源基准上保持 **`0.0%`（`0/24`）结构误报率**；
   - `verify_edit` 与 `compare_revision`（`replica normative diff`）自动拦截「为去套话反而改出机翻造词或病句」的二阶退化，`PostToolUse` 钩子同步扩展支持 `.typ` Typst 简历源码扫描。
3. **合成基准病句清洗**：保留本报告 `6 / 10 = 60.0%`（`κ = 0.2857`）原始封存评测记录不变，同时将 `benchmarks/phase3_boundary_train_10.json`（`T02`）与 `benchmarks/phase3_sealed_holdout_10.json`（`S01`、`S03`）中的合成机翻词与缺宾语病句全部清洗并重出选票。

# Replica 形式化构想与底层架构剖析（Formal Architecture & Epistemic Design）

> 本文档面向希望理解 Replica 底层数学构想、认知提取模型与工程边界的开源贡献者与研究者。所有核心算法均由纯 Python 3.12+ 标准库实现（零第三方依赖），可逐行对照源码复现。

<p align="center">
  <img src="assets/architecture-concept.svg" alt="Replica Formal Architecture and Epistemic Closed-Loop Diagram" width="100%"/>
</p>

> 可编辑拓扑源码：[`docs/assets/architecture-flow.d2`](assets/architecture-flow.d2)（可直接运行 `d2 docs/assets/architecture-flow.d2 out.svg` 重新编译）。

---

## 0. 核心命题：四个正交的第一性原理问题

Replica 并不是一个“把禁词表塞进 Prompt”的外壳脚本，而是针对**个人沟通与品味迁移**中的四个底层结构性瓶颈构建的闭环系统：

| 支柱 | 对应学科问题 | 为什么只靠调 Prompt 永远解不掉 | Replica 形式化机制与源码落点 |
|---|---|---|---|
| **Pillar 0** | **隐性品味提取瓶颈**（Polanyi's Paradox & 人类认知税） | 人脑里的品味是判别器（Recognition），不是规则手册（Recall）；让人写风格 Prompt 会陷入“不知道说什么”，让人做几百张偏好考卷又必然因认知疲劳放弃。 | 输入介质可信度权重 $w(m)$ + ASR 语音口水词降权 + 真实工作流“挑刺即提取”闭环（[`media.py`](../src/replica/media.py)、[`learner.py`](../src/replica/learner.py)、[`critique.py`](../src/replica/critique.py)） |
| **Pillar 1** | **信息论风格表征与先验坍塌**（Prior Collapse） | 空洞风格形容词的信息熵极低，压不住 LLM 的 RLHF 模板先验；混入随手笔记又会污染正式外发语域。 | 确定性 80/20 封存切分 + `L1/L2/L3` 三层指纹 + Dirichlet 平滑个人对数几率惊异度 $\delta(w)$ + 可验证锚点信噪比 $\text{SFR}$（[`stylometry.py`](../src/replica/stylometry.py)、[`compiler.py`](../src/replica/compiler.py)、[`information.py`](../src/replica/information.py)） |
| **Pillar 2** | **控制论开环漂移**（Open-Loop Drift & Attention Priming） | 起草时塞入禁词表会触发注意力反向激活；只靠 Prompt 提醒自检在短对话里会被 Agent 静默跳过。 | Stage 1 纯正例 + 输出 Casualness 光谱投影与 Stage 2 零 LLM 确定性门禁物理拆离 + `verify-edit` 事实守恒 + Claude Code `exit 2` 隐私硬阻断 Hook（[`packer.py`](../src/replica/packer.py)、[`linter.py`](../src/replica/linter.py)、[`llm.py`](../src/replica/llm.py)、[`replica_hook.py`](../skills/replica/scripts/replica_hook.py)） |
| **Pillar 3** | **评测科学与自知盲区**（Authenticity Gap & Overconfidence） | 作者主观“像不像”与实测贴合度相关性极低（`ACL 2026`, $r = 0.244$）；工具往往对冷启动场景盲目自信。 | 55 份 SHA-256 锁定公开基准 `eval` + 三臂封存盲测竞技场 `arena`（精确二项符号检验）+ 5 维自知评估引擎 `status`（[`evaluator.py`](../src/replica/evaluator.py)、[`arena.py`](../src/replica/arena.py)、[`awareness.py`](../src/replica/awareness.py)） |

---

## 1. Pillar 0：输入介质权重矩阵与输出 Casualness 光谱

所有个人文本并不具备同等风格权威。Replica 把**输入侧信噪比**与**输出侧随意度**拆成两个正交矩阵（[`src/replica/media.py`](../src/replica/media.py)）：

### 1.1 输入介质可信度权重 $w(m)$

| Tier | 介质类型 | 默认权重 $w(m)$ | 可提取正例 | 可定 L1 节奏 | 可建个人词表 | 可抽纠偏意图 | 设计理由 |
|---|---|---:|---|---|---|---|---|
| **Tier 1** | `curated_outbound`（`.eml` / 定稿外发） | `1.00` | 是 | 是 | 是 | 是 | 经过人手定稿并承担真实对外后果，权威度最高 |
| **Tier 2** | `deliberate_prose`（`.md/.txt` 刻意写作） | `0.80` | 是 | 是 | 是 | 是 | 清晰书面表达，但略弱于真实高风险外发定稿 |
| **Tier 3** | `informal_notes`（`.html` / Flomo 随手笔记） | `0.45` | 仅限笔记/口语 | 仅限笔记 | 是 | 是 | 极佳的个人词汇与 L3 逻辑连接词来源，但跨语域节奏距离极大（实测 $d \approx 0.98$），必须隔离出正式外联正例 |
| **Tier 4** | `agent_session`（Coding Agent 会话 `.jsonl`） | `0.25`（ASR 降权 `0.15`） | 否 | 否 | 否 | 是 | 混有大量语音输入口水词与工程工具指令；仅允许经双层锚定过滤后提取**纠偏意图**，严禁污染标点节奏或词表 |

### 1.2 输出场景 Casualness 光谱 $c(s)$ 与判例继承 DAG

| 输出场景 | Casualness $c(s)$ | 允许的正例 Tier | 默认纯文本 | 判例继承链（[`critique.py`](../src/replica/critique.py)） |
|---|---:|---|---|---|
| `resume` | `0.10` | `[1, 2]` | 是 | `all` → `email` → `outreach` → `resume` |
| `outreach` | `0.30` | `[1, 2]` | 是 | `all` → `email` → `outreach` |
| `email` | `0.40` | `[1, 2]` | 是 | `all` → `email` |
| `general` | `0.50` | `[1, 2]` | 否 | `all` → `general` |
| `speech` | `0.60` | `[1, 2, 3]` | 否 | `all` → `speech` |
| `sms` | `0.85` | `[1, 2, 3]` | 是 | `all` → `sms`（不继承正式邮件约束） |
| `notes` | `0.90` | `[1, 2, 3]` | 否 | `all` → `notes` |

---

## 2. Pillar 1：信息论表征与数学量化公式

1. **三层风格指纹 $\Phi(D) = (\Phi_{L1}, \Phi_{L2}, \Phi_{L3})$**（[`stylometry.py`](../src/replica/stylometry.py)）：
   - $\Phi_{L1}$：句长中位数、中英双语分句中位数、句长突发度 $B = \frac{\sigma - \mu}{\sigma + \mu}$、标点每千字密度、ASCII 代码混排占比。
   - $\Phi_{L2}$：每篇段落数与每段句数中位数、问句比例、开篇分类（区分 `direct_greeting` 如 `你好/Hi` 与 `stiff_pleasantry` 如 `您好/拜读/Dear`）与收尾偏置。
   - $\Phi_{L3}$：审慎校准词 vs 绝对化吹嘘词比例（`calibration_ratio`）、闭类逻辑连接词差量（绝不抓业务主题词，避免过拟合）。
2. **Dirichlet 平滑个人对数几率惊异度（启发式先验）**（[`information.py`](../src/replica/information.py)，借用 Monroe et al. 2008 *Fighting Words* 公式）：
   $$\delta(w) = \log_2 \frac{r_{\text{AI}}(w) + \alpha}{r_{\text{author}}(w) + \alpha}, \quad \alpha = 0.25$$
   两项均归一化到每万字频率。当作者本人在语料里确实常用某词时，$\delta(w) \le 0$（零惩罚）；当模型硬塞入作者 0 命中的 AI 行话时，$\delta(w) \gg 0$（量化为比特数）。**诚实说明**：当前 $r_{\text{AI}}(w)$ 采用源码中可直接审阅的**启发式先验权重表**（而非大规模 AI 语料实测 MLE），`Taste Index`（0–100）同样是透明线性评分表，用于 Before→After 改稿对照与人工审查配合。
3. **可验证锚点信噪比与相邻句锚点检验**：
   $$\text{SFR} = \frac{A_{\text{verifiable}} + 1}{F_{\text{fluff}} + 1}$$
   其中 $A_{\text{verifiable}}$ 统计 URL、PR/Issue 编号、带单位定量指标与标准技术标识。高强度自吹主张检查采用**同段相邻句窗口**（允许“第 1 句陈述贡献 + 第 2 句紧跟 PR/URL”），但对无法由外部读者定级的自造架构黑话一律无条件拦截。

---

## 3. Pillar 3a：封存自检与可审计诊断清单（`replica status` 如何自查盲区？）

Replica 不再把学习状态隐藏在零散配置里，而是通过 **`replica status`**（[`src/replica/awareness.py`](../src/replica/awareness.py)）将**确定性封存泛化自检（D3）**与**4 项可审计工程诊断表（D1/D2/D4/D5，总分 `0–100`）**合并输出（明确作为工程自检清单，而非宣称贝叶斯后验概率）：

1. **输入语料与介质覆盖（`0–25`）**：随手笔记上限封顶 `10/25`，必须补齐 Tier 1/2 精修文本才能解锁剩余 `15/25`，防止拿 500 条日记自欺欺人。
2. **个人词表惊异度就绪度（`0–20`）**：`lexicon.json` 跨过 `5,000` 字启动门槛后按对数平滑饱和至 `50,000+` 字。
3. **封存集跨样本泛化自检（`0–25`）**：离线比对 `holdout.json` 内 `train_profile` 与未见过的 `holdout_profile`（零原文留存）：
   - `L1` 节奏距离 $d(\Phi_{\text{train}}, \Phi_{\text{holdout}})$（越低越稳定，`0.05–0.12` 代表作者节奏高度可学）；
   - `L2` 开篇/收尾结构一致性；
   - `L3` Top-5 闭类连接词在未见封存集上的重合率。
4. **人类纠偏与 L3 认知蒸馏成熟度（`0–15`）**：评估 `critiques.jsonl` 在 `voice / structure / substance` 三类上的多样性、`voice-card.md` 是否完成 `## 4. L3` 提炼，以及 `observe` 改稿对数量。
5. **护栏与身份锚点完备度（`0–15`）**：检查 `identity.md` 是否已替换默认模板、`privacy.toml` 是否激活敏感词拦截、`voice-card.md` 是否有足量合规正例。

最终输出**分场景就绪矩阵（`READY` / `PARTIAL` / `COLD_START`）**、**显式盲区列表（What Replica Does NOT Know Yet）**，以及按“最低人类认知税 × 最高信息增益”排序的下一步动作。

---

## 4. 公开可复现分离度（`python3 -m replica eval` 一键复现）与诚实边界

以下所有数字均直接来自仓库内置的 **55 份 SHA-256 锁定公开样本**（[`benchmarks/`](../benchmarks/README.md)），任何人克隆仓库执行 `PYTHONPATH=src python3 -m replica eval` 均可在 `<100ms` 内原样复现：

- **2022 前开源工程文档 · 内部 Train(7) vs Unseen Holdout(2)**：节奏距离 **`d = 0.155`**（突发度 `B = -0.237`，立场校准比 `1.0`）。
- **2022 前开源工程文档 vs AI Slop 基准套件（25 篇）**：节奏距离 **`d = 0.313`**（`2.0×`；AI 套件句长极端机械均一 `B = -0.414`，立场校准比跌至 `0.0`）。
- **公开跨语域 Email(5) vs SMS(4)**：节奏距离 **`d = 0.522`**（`3.4×`）——直接从公开可复现数据证明不同输出场景必须按 Casualness 与 Tier 做硬隔离。

> 真实私有语料上的详细踩坑演化记录（含脱敏案例）见 [`docs/dogfooding-log.md`](dogfooding-log.md)。

**诚实的边界声明**：当前 `v0.4.3` 已扎实解决**表达层（Voice）、隐私与事实守恒门禁、介质隔离与封存自检**；但真实高风险实战同时暴露出下一代主攻前沿（M4–M5）：① **内容层（Substance）的 STAR 因果闭合度与去平庸化区分度**；② 开放词表 N-gram Log-Odds 与防 Goodhart 刷分惩罚；③ 基于真实 BYOK 模型的公开多作者盲测实验报告；④ 基于 BOED / GATE 思路的极简主动对比微探针（`O(log N)` 替代题海问卷）。详见 [`ROADMAP.md`](../ROADMAP.md)。

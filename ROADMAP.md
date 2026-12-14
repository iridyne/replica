# Replica Target & Roadmap

> 从一次个人写作实战里整理出来的开源个人声音复刻与去 AI 味工具。

---

## 一、定位与目标（Target）

Replica 最初为了解决写简历与技术沟通时 AI 辅助反复失真的问题而搭建。做完第一轮实践后我们发现，市面上现有的声音蒸馏与去 AI 味工具要么停留在零散的 Prompt 技巧，要么在去掉套话的同时把作者自己的表达特征一起洗平。

本项目的长期目标，是把现有开源实践与学术文献中真正有效的方法收拢到一起，补上确定性校验和个人声纹边界这两块短板。最终要交付一套**通用、开箱即用、可定量验证**的标准工作流与零依赖工具包，让其他写作者和开发者也能在 10 分钟内基于自己的历史文本跑通。

明确边界如下（Non-Goals）：

- 不做概率式 AI 检测器规避或同义词洗稿，所有检查围绕事实守恒、结构清晰与个人表达一致性展开。
- 不靠强塞口头禅、错别字或情绪感叹号制造伪装出来的人味。
- 核心 CLI 与计量、门禁、差分记录工具保持零第三方运行时依赖，仅依赖 Python 3.12+ 标准库。

---

## 二、集百家之长，弃各家之短

在工程动手前，我们先对四大方向的公开代码与一手论文做了逐仓核验（完整证据索引见 [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md)、[`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md)、[`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) 与 [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md)）。

| 流派与代表来源 | 吸收的精华 | 抛弃的缺陷 |
|---|---|---|
| **声音与人设蒸馏流派**<br>`nuwa-skill` / `distilly` / `ex-skill` / `writing-dna-skill` / `writing-style-skill` / `written-voice-replication` | 借鉴分层认知蒸馏（视角、决策骨与表达风格分离）、负样本约束，也将句长与标点统计量写进风格档案。 | 拒绝在 `~10` 条样本上强行拟合复杂结构，拒绝混用私密随笔与正式沟通；同时修正开源脚本截断长文的问题，保留完整改稿记录。 |
| **实证与规则去 AI 味流派**<br>`nofluff.0x01.me`、`lieflat-less-ai-tone`、`shuorenhua`、`qu-ai-wei`、`Stop-Slop-v2`、`dislop` | 吸收 `nofluff` 的删除测试与追问测试、基于大规模语料证伪误区的克制原则，以及字数留存率、数字和 URL 事实守恒硬判机制。 | 拒绝把几十条禁用词表塞进起稿提示词引发注意力和词汇躲避，拒绝只做表面近义词替换，也拒绝把正常书面长句当成病句误删。 |
| **活人感与叙事写作流派**<br>`human-writing`、`speak-human-tw`、`sepia` | 吸收材料先行与说话位置确认、初稿与改稿两阶段隔离、信息密度不均等分布，以及坚决拒绝表演口语和假不确定的底线。 | 拒绝脱离个人日常表达习惯的强制第一人称改写，避免用论坛体套话掩盖空洞内容。 |
| **学术蒸馏与微调流派**<br>Google GKD、`Distilling Step-by-Step`、`ACL 2026`、`MIRROR-F` | 吸收同分布反馈学习、先提取真实判断逻辑再蒸馏的数据组织，以及多作者盲测对比框架。 | 拒绝在不平衡语料上直接跑 SFT 或 LoRA 微调，因为这会造成正式语域污染与个人声纹退化，同时明确 `ACL 2026` 证实的单纯润色必然丢失具体数字和个人特征。 |

---

## 三、五项原创范式创新

Replica 并没有停留在清单汇总，而是在交叉对比后确立了五个机制创新：

1. **三层解耦生成架构**
   起稿阶段（Stage 1）只加载 `nofluff` 极简原则与 3 到 6 段经过挑选的原声正例，从源头避免禁词表污染注意力。定稿检查阶段（Stage 2）完全脱离大模型，交给零依赖脚本跑客观缺陷和结构建议扫描，确保改动可定位、可重复。

2. **语域隔离的 L1 计量画像与标定**
   个人在私密笔记与对外正式邮件中的停顿节奏天然不同。[`src/replica/stylometry.py`](src/replica/stylometry.py) 按每千字归一化提取句长、分句长、突发度与标点密度，[`src/replica/linter.py`](src/replica/linter.py) 则按 `notes`、`email` 与 `general` 分档设置门限，防止拿日记标准误杀技术邮件。

3. **中文二阶 AI 味结构检测与事实守恒门禁**
   删掉显性套话后，模型仍会用错配方式制造违和感：给抽象造词强穿口语外衣、在一句话里塞进三步流水线，或者堆叠长定语。针对这类二阶问题，Checker 重点拦截单句三步压缩链、体态助词断界后的超长前置定语、中文括号 URL 误吞，并搭配 `verify-edit` 在改稿后核对数字与链接，保证关键信息零丢失。

4. **全量改稿差分飞轮**
   通过 [`src/replica/observer.py`](src/replica/observer.py) 记录未经截断的 `original -> final` 全文对照，并强制归类为 `fact`、`voice` 或 `slop`。每一次人手修改都在给规则校准和未来偏好数据攒真值，形成持续收敛的反馈环。

5. **证据门控的能力升级门槛**
   项目把最容易被滥用的 LoRA 微调退回成可选的 Stage 3。只有当用户攒够特定语域的高质量定稿，并且在封存盲测集上证明少量正例提示已经触及上限时，才导出偏好对做条件微调，不拿重型训练掩盖基础语料不足。

---

## 四、分阶段演进路线图（M0 至 M5）

### M0：方法论确立与单机原型验证（已完成）

- 交付一手调研基线，涵盖 19 个外部工具与多篇 2023 至 2026 年风格迁移研究。
- 落地零依赖核心模块 `stylometry`、`linter`、`observer` 与 `cli`，提供 `profile`、`lint`、`verify-edit`、`observe` 与一键 `demo` 命令。
- 完成中文语域预设与误报标定，10 项单元测试及严格邮件检验全部通过，详见 [`docs/research/architecture.md`](docs/research/architecture.md) 与 [`examples/voice-card.example.md`](examples/voice-card.example.md)。

### M1：面向新用户的 10 分钟开箱体系与四层个人副本（`v0.2.0` 已落地核心组件，待跨作者盲测校准）

- 已实现 `replica quickstart` 与 `replica init --bundle`（[`src/replica/compiler.py`](src/replica/compiler.py)）：除生成 `voice-card.md` 与 `replica.toml` 外，可幂等搭建 `.replica/` 四层包（`identity.md`、`privacy.toml`、`memory/{projects.md,people.md,prefs.toml}`），并消除正例挑选中的父子片段重合与同源扎堆。
- 已落地 Layer-2 场景与受众编译器 `replica pack`（[`src/replica/packer.py`](src/replica/packer.py)）：支持 `sms`、`email`、`outreach`、`resume`、`speech` 场景最小切片，自动剥离 `<!-- visibility: private -->` 与私密块（早期的日历 `.ics` 场景已移除）。
- 已落地 Layer-3 发送前隐私与分语域门禁（[`src/replica/linter.py`](src/replica/linter.py)）：新增 `sms`（拦截 `您好/盼复/顺颂商祺` 客套头）与 `speech`（拦截超长气口从句）预设，并支持加载 `privacy.toml` 对外发敏感词/正则执行脱敏硬拦截（不可被 `disabled_rules` 关闭）。
- 已落地 Layer-4 零摩擦改稿学习器 `replica learn`（[`src/replica/learner.py`](src/replica/learner.py)）：直接扫描成对 `draft/final` 目录、本地 `git log` 变更或 `observe` JSONL 台账，提取高频删改词与停顿节奏偏移，输出待人审的 `replica.toml` 补丁。
- 已更新一句话触发式 [`skills/replica/SKILL.md`](skills/replica/SKILL.md) 与合成场景演示套件（`examples/demo_replica/`、`examples/demo_pairs/`），后续进入 M2–M4 多作者盲测与误报率统计基准建设。

### M2：跨语域校准基准与误报治理（真实语料评测闭环已落地）

- 已上线 `replica eval` 基准测试模块与 CLI（[`src/replica/evaluator.py`](src/replica/evaluator.py)、[`benchmarks/README.md`](benchmarks/README.md)）：汇总 `9` 篇 2022 年前开源中文文档（MIT / Apache-2.0，固定 commit SHA 与 SHA-256）、`15` 篇分场景样本、`16` 条负样本及 `6` 组 `verify-edit` 对照；实测捕获并修正 `zh-long-pre-modifier` 与 `zh-unprompted-negation` 真实误报，将结构性误报率由 `20.8%` 压至 `0.0%`（召回率 `100.0%`）。
- 确立并写死误报门禁：新增中文规则如果在人类正样本集上误报率超过 `5%`（`--max-fp-rate 0.05`），直接拒绝合入默认配置；同时支持 `--corpus <dir>` 在本地直接用真实写作历史复核误报率。
- 仍留待后续完善：持续扩充多位不同人类作者的无 AI 辅助长短文，并将 `learn` 提取的高频改动习惯进一步自动化闭环进个人 `voice-card` 迭代。

### M3：端到端封存盲测、L2/L3 蒸馏、原生 Hook 与零摩擦会话挖掘（`v0.4.0` 核心引擎已落地）

- 已落地 **L1 + L2 + L3 风格指纹与 80/20 自动封存切分**（[`src/replica/stylometry.py`](src/replica/stylometry.py)、[`src/replica/compiler.py`](src/replica/compiler.py)）：除 L1 标点/句长外，提取 L2 段落与开篇/收尾结构、L3 校准立场与闭类连接词差量；语料达到 `>=5` 篇时在编译前确定性切出 20% 封存测试集（`.replica/holdout.json`，零原文泄露）并配套 `replica distill` Delta-Only 认知提炼提示词。
- 已落地 **端到端三臂封存盲测竞技场**（[`src/replica/arena.py`](src/replica/arena.py)）：`replica arena` 同台对比 `bare_llm` / `generic_humanizer` / `replica`，客观计算数字链接留存率、隐私零泄露率、去 AI 味通过率与封存集节奏距离，生成确定性打乱的匿名选票，并用 `replica arena --score-votes` 计算精确双侧二项符号检验 $p$ 值。
- 已落地 **Claude Code 原生确定性 Hook**（[`hooks/hooks.json`](hooks/hooks.json)、[`skills/replica/scripts/replica_hook.py`](skills/replica/scripts/replica_hook.py)）：仅拦截外发稿件路径，正常写代码零打扰；命中 `privacy.toml` 强制 `exit 2` fail-closed 阻断，命中 AI 味或缺陷通过 `PostToolUse` `additionalContext` 自动回传精确行号。
- 已落地 **零摩擦会话追踪挖掘器**（`replica learn --from-sessions`，[`src/replica/learner.py`](src/replica/learner.py)）：直接解析本机 Claude Code / Codex JSONL 会话日志，自动抽取用户真实打回/纠偏回合生成 `critiques.jsonl` 判例与 `replica.toml` 禁用词补丁。
- 已落地 **零依赖 BYOK 独立执行器**（[`src/replica/llm.py`](src/replica/llm.py)）与 `.eml` 原始邮件导入，支持 OpenAI 兼容接口、Anthropic 与本地 Ollama 自动门禁修补重试。

### M4：对外多作者盲测实证与跨 Harness 深化（当前公开主攻方向）

- 在至少 **3 位不同写作者 × 2 种以上公开文体 × 主流模型** 上运行 `replica arena` 真实封存盲测，公开可复现实验报告（含事实留存率、匿名胜率、符号检验 $p$ 值、Token 代价与失败案例账本），彻底用实证回答“端到端到底比裸模型和通用 Humanizer 强多少”。
- 扩展 L3 认知与论证结构量化：从当前闭类连接词与立场校准指标，推进到**作者 vs 通用语料 Log-Odds N-gram 差量**与**跨语域论证转折拓扑**，同时严格防主题词过拟合。
- 补齐 Codex / Cursor 原生 Hook 适配与可选 MCP 门禁，并将 `verify-edit` 从数字/URL/代码标识扩展至专有名词、版本约束与限定词强度守恒。
- 面向在单语域积累 50 篇以上高质量 `original -> final` 改稿对的用户，提供标准 JSONL 偏好数据导出器（Stage 3 条件微调接口），核心包体持续零依赖。

### M5：从「像不像我」到「好不好」与 Layer 0 可读性底座（`v0.5.0`，实证边界已确立）

- 已落地 `replica normative {score, diff, benchmark, export-blind-sheet}`（[`src/replica/normative.py`](src/replica/normative.py)）、第三阶段边界归纳引擎 `replica induce {export-ballot, compile, evaluate, apply}`（[`src/replica/induce.py`](src/replica/induce.py)）以及 **Layer 0（`80% ASD-STE100` + 中文反语病/反机翻造词 + 语料入库防自污染门禁）**。
- 第二阶段与两轮样本外重测（[`docs/research/normative-goodness-phase2.md`](docs/research/normative-goodness-phase2.md)、[`docs/research/normative-goodness-oos-prereg.md`](docs/research/normative-goodness-oos-prereg.md)）：成对盲评 100%，单条无参照打分跌至 42.5%–85%；v0.5 初版单条打分在两轮样本外重测上仅 24% / 29%（未过 80% 门槛），暴露了“缩分母反被扣分”“误伤正常中文冒号句”“删掉‘假说’反获高分”三个缺陷。
- 修复上述 3 个缺陷并新增对照原文审计 `replica normative diff` 后，在全新领域 `U01–U12`（24 对零重叠样本，[`docs/research/normative-revision-audit-v2-prereg.md`](docs/research/normative-revision-audit-v2-prereg.md)）冻结重测：**误拦率降至 `0 / 11 = 0.0%`（红灯精确率 `6 / 6 = 100%`），检出率 `6 / 13 = 46.2%`（未过 75% 召回门槛）**——划定了确定性规则的真实分工（只做零误伤护栏，不冒充语义裁判）。
- 第三阶段作者真人 `10+10` 盲测（[`docs/research/normative-phase3-human-eval.md`](docs/research/normative-phase3-human-eval.md)）：封存集实测 **`6 / 10 = 60.0%`（`κ = 0.2857`，未过 80% 门槛）**，意外揭示了两个关键实证结论：① 作者真实品味与「AI 假想资深工程师人设」在 `10` 题中有 `8` 题相反；② **语法通顺与反机翻（Layer 0）优先级高于单字禁词表**（哪怕删光套话，出现 `针对…缺宾语`、`提案已试运行` 主谓错位或 `差异评论/API 契约/确认卡点` 直译生造词也会被一票否决）。据此已在 `v0.5.0` 补齐 `Layer 0` 双语规则（55 份人类基准保持 `0.0%` 误报）与语料入库防污染门禁。

---

## 五、红队审视：5 大核心短板、信息论量化与严格自用验收账本（System Under Test）

> 本节故意把 Replica 放到**“苛刻的资深工程师 60 秒红队审视 + 真实高风险自用（Dogfooding）”**之下，显式锁定 5 个决定本项目究竟是“许愿式 vibe-coding 壳子”还是“真正融入高品味且可数学量化的 Agent Harness 系统”的核心攻坚目标，防止在迭代中丢失焦点或自欺欺人：

| # | 底层短板（第一性原理归因） | 面试官 / 审阅者 60 秒尖锐追问 | `v0.4.1` 已落地进度 | 下一阶段必须打穿的终态（M4+） |
|---|---|---|---|---|
| **G0** | **隐性品味提取瓶颈（Polanyi's Paradox / 人类认知税）** | “让人写风格 Prompt 写不出来，让人做几百道偏好问卷又没人坚持——你凭什么高效提取人脑中说不出口的沟通与品味？” | 已落地**三层零/低摩擦被动提取通道**：① **输入介质可信度矩阵**（`media.py`，Tier 1 邮件 `1.00` > Tier 2 长文 `0.80` > Tier 3 笔记 `0.45` > Tier 4 会话 `0.25/0.15 ASR 降权`）+ **输出场景 Casualness 光谱**（`resume 0.10` 到 `notes 0.90`）；② **真实工作流挑刺挖掘**（`learn --from-sessions` / `observe` / `critique`，用 Recognition 绕过 Recall）；③ **数学惊异度先压缩再确认**（`replica score`） | **M5 前沿探索 — 极简高信息增益边界探针（Active Contrastive Micro-Probes）**：参考 BOED / GATE 思路，在冷启动或边界冲突时，固定事实仅变异单一风格轴，用 3–5 组最小 A/B 微差分以 $O(\log N)$ 逼近品味边界，彻底替代题海式问卷 |
| **G1** | **风格蒸馏深度不足**（信息论：Prior Collapse） | “你提取的不就是标点密度 + 挑 4 段话吗？和直接往 Prompt 里贴几段旧文有什么本质区别？” | 已升级至 **L1 节奏 + L2 段落/开篇收尾结构 + L3 校准立场与闭类连接词** + **Dirichlet 平滑个人对数几率惊异度（`replica score`）** + 自动 **20% 封存切分（`holdout.json`）** + `replica distill` | 引入**全词表作者 vs 参照语料 Log-Odds N-gram 差量分布**与自动化跨文档论证拓扑提取，并用封存集实测验证 L2/L3 相对纯 L1 的增量收益 |
| **G2** | **端到端生成盲测实证缺口**（评测科学：Authenticity Gap $r=0.244$） | “正则 100% 召回只能说明你的 Linter 没写错，能不能拿出端到端盲测数据证明 Replica 真的比裸模型和 `Humanizer-zh` 更像作者且不丢事实？” | 已建成 **`replica arena` 三臂封存盲测引擎**（客观事实/隐私/封存节奏距离 + 匿名打乱选票 + 精确二项符号检验）与 4 题合成样例 | 使用真实 BYOK 模型在 **≥20 题真实封存任务、≥3 位不同作者** 上跑完盲测，将原始匿名对、胜率表、Token 成本与反例全部公开落盘 |
| **G3** | **Agent 侧机械强制覆盖面**（控制论：开环 Prompt 漂移） | “Prompt 让 Agent 调 `check`，短对话它跳过不调怎么办？非 Claude Code 运行时怎么办？” | 已交付 **Claude Code 原生 `PostToolUse` Hook**（`hooks/hooks.json`，外发稿件自动门禁，隐私词 `exit 2` 硬阻断，写代码零干扰） | 扩展支持 **Stop Hook 外发终检**、**Codex / Cursor 钩子适配**及可配置的 `.replica/replica.toml` `hook_globs` 白名单 |
| **G4** | **真实反馈飞轮与数据清洗**（控制论：零摩擦闭环） | “现实里没人会每天手动建 `draft.md`/`final.md`，你的自我进化飞轮怎么防止一周后变僵尸？” | 已交付 **`replica learn --from-sessions`**，直接解析本机 Claude Code / Codex JSONL 会话日志，自动抽取纠偏判例与禁用词补丁 | 补齐“助手初稿 → 用户多轮修改 → 最终发出的真实版本（如 `.eml` / git commit）”自动配对，以及判例去重过期与回归防漂移测试 |
| **G5** | **高风险实战严格自用验收（Strict Dogfooding Gate）** | “你自己在写求职自荐信、简历、关键商务沟通这种高淘汰率文本时，Replica 真的学到了你的选词品味和判断精髓，还是还要你自己大改？” | 已落地 **`replica score`**（量化个人对数几率惊异度 `bits/100c`、硬锚点/废话信噪比 `SFR` 与无锚自吹炸弹），并完成 **Dogfood Tests A / B / C 全链路实测**：① 语音/口吻/去 AI 味/输入介质权重/输出场景隔离已通过真实高风险外联邮件验收；② Test C 同时反向暴露出超越“风格层”的下一层边界——**内容层 STAR 因果闭环（不能止步于“查出了问题”而无后续动作与结果）与去平庸化区分度**，已写进真实 `critiques.jsonl` 判例 | **长期硬交付门禁**：在持续追踪真实高风险外发「零手改直接可发率（First-Pass Accept Rate）」的同时，将 Test C 抽出的 **Substance 层（STAR 因果闭合度 + 去平庸化机制区分度）** 纳入 `information.py` / Cold Critic 下一代可量化校验 |

### 二次逆向红队审计发现的 5 个现存技术漏洞（`v0.4.2` 透明登记，防自欺）

1. **固定先验词表上限（`information.py`）**：目前 `compute_personal_log_odds` 只在 `~78` 个 AI 先验词上计算 $\delta(w)$；若模型换用词表外的僵硬书面词（如 `鉴于上述考量` / `致力于打造`），惊异度会漏报为 `0.00 bits`。**解法**：升级为基于全语料字符/词 N-gram 的开放词表 Dirichlet Log-Odds 分布模型。
2. **`Taste Index` 防 Goodhart 刷分漏洞**：当前 `anchor_bonus` 按每百字硬锚点数线性加分，如果有人在短文里恶意堆砌 8 个技术缩写（`Python SQL Docker MCP RAG CI AST SSH`）而不成完整句式，也能刷出 `100.0`。**解法**：引入句法连贯度与 L2 段落节奏惩罚项，并把 `Taste Index` 与 `verify-edit` / 封存集距离耦合。
3. **`replica arena` 尚未公开真实 LLM 跑分榜单**：当前 35 项单测只验证了 `arena` 引擎与统计检验逻辑正确（mock），尚未在真实 BYOK 模型（如 Claude / DeepSeek / GPT）上跑完 ≥20 题封存任务并提交可复现实验报告与失败案例。
4. ~~**`detect_unanchored_claims` 的单句边界脆性**~~（**已修复前半部分**：已升级为同段相邻句锚点绑定，保留对自造概念的无条件拦截；仍待补齐对“不命中固定架构名词表的隐蔽自吹”的泛化检测）。
5. **单作者 Dogfooding 过拟合风险**：所有实战调校目前均来自单一作者的写作习惯，尚未经过 ≥3 位陌生作者真实语料的跨样本检验。公开后需优先通过社区 `replica eval --corpus` 反馈收集跨作者误报边界。

---

## 六、成功判据（Definition of Success）

只有同时满足下面四条硬标准，Replica 才算真正从个人笔记升级为可推广的通用标准：

1. **上手速度**：新用户准备好本地过往文稿，10 分钟内无需额外安装包就能生成个人声纹档案与首张 `voice-card` 并跑通 `lint`。
2. **事实安全**：经过任何 Stage 2 改稿建议处理后的文本，关键数值与来源链接保留率达到 `100%`。
3. **低误报率**：在标准人类工程短文与书面长文中，严格模式误报率低于 `5%`，不逼着作者改成无菌的流水线句子。
4. **盲测有效**：在封存测试集上，经过 Replica 产出的稿件在匿名评审中的「最像原作者且无 AI 感」得票率稳定高于裸模型直出及常规通用润色模板。

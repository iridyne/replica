# Replica

简体中文 | [English](README.en.md)

[![CI](https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg)](https://github.com/iridyne/replica/actions/workflows/ci.yml)
[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**把你自己的笔记和旧邮件喂给 AI Agent，让 Claude Code / Codex / Cursor（或你自配的 BYOK 模型）用你的语气说话。删掉 AI 套话，但数字、链接、对象关系和日程原样保留。**

> 纯 Python 3.12+ 标准库零依赖，为 AI Agent Harness 原生设计。开源仓库只包含方法论、确定性门禁、Claude Code 原生 Hook、合成样本与公开基准，绝不预装任何个人语料或密钥——你在本地 `.replica/` 里用自己的历史文本几秒编译风格库，全程归自己掌控。

---

## 10 秒看懂差别：同样是「周四约改期 + 同步项目进展」

| 方案 | 实际输出 | 问题在哪 |
|---|---|---|
| **裸大模型直出** | *“您好！值得注意的是，我们持续赋能构建闭环……明天全天期待沟通，顺颂商祺！”* | 堆满 AI 套话、不知道对方和你很熟、也不知道你明早 10 点有会。 |
| **普通去 AI 味 Prompt** | *“我最近在优化构建脚本，如果明天方便可以聊聊。”* | 词洗干净了，但顺手把 `40m -> 6m` 的真实指标和日程冲突全洗没了。 |
| **Replica + 你的 Agent** | *“Alex，明早 10 点有冲突，15:00 后我有整块空闲。构建管线加完清单校验后冷构建排查从 40m 降到 6m，你看 15:30 过一下细节？”* | Agent 先抽你的原声正例、对象关系、真实指标与 `.ics` 空档（自动剥离隐私段落），写完再经零模型硬门禁与原生 Hook 拦住 AI 腔、隐私泄密和丢数字。 |

---

## 30 秒装进你的 AI Agent（第一顺位：Claude Code / Codex / Cursor）

你不需要背命令——**装好 Skill / 插件后，交给你的 Coding Agent 自动执行**。

### 1. 安装（三选一）

```text
# 最省事：直接把这句贴进 Claude Code / Codex / Cursor 对话框
帮我安装这个 skill：https://github.com/iridyne/replica
```

```bash
# 或一行命令装入全部支持 AgentSkills 的工具
npx skills add https://github.com/iridyne/replica
```

```text
# 或在 Claude Code 中作为原生插件安装（自动激活 Skill + PostToolUse 隐私/去 AI 味 Hook）
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

### 2. 把语料目录交给 Agent，一句话直接用

原生支持 `.md` / `.txt` / Flomo·Notion `.html` / `.eml` 已发邮件 / `.jsonl`：

| 你对 Agent 说 | Replica 自动在后台跑什么 |
|---|---|
| `用 replica 扫描 ./my-notes 帮我建好 .replica 风格库` | `quickstart` 编译 L1 节奏、L2 段落与开篇收尾结构、L3 立场校准与闭类连接词、零命中词表（`lexicon.json`）并自动切出 **20% 封存测试集（`holdout.json`）** |
| `跑一下 replica distill 提炼我的 L3 表达与决策差量` | 基于训练集输出 Delta-Only 提炼提示词（过滤掉“裸模型本来就会说”的废话），不偷看封存集 |
| `用我的口吻给 Alex 回条微信：下午 15:00 后有空，不要客套话` | `pack --scene sms` 剥离隐私块切片 → Agent 起草 → `check --stdin --strict --json` + 原生 Hook 门禁拦截后再发给你 |
| `从我本机的 Claude Code / Codex 会话里自动学习我打回过哪些 AI 表达` | `learn --from-sessions` 直接解析本机 JSONL 会话日志，零手工摩擦把你的真实纠偏抽成 `critiques.jsonl` 与规则补丁 |
| `用 replica arena 盲测裸模型、通用去 AI 味和 Replica 谁更好` | 同台跑 3 路对比，客观算数字留存率、隐私零泄露率、封存集节奏距离，生成随机打乱的匿名选票并算精确二项检验 $p$ 值 |

---

## 为什么现有工具都只解决了一半？（第一性原理拆解）

市面上围绕“让 AI 像人一样写作”的工具几乎全踩在三个底层问题上——如果只换 Prompt 写法，这三个问题在原理上解不掉：

1. **信息论问题：RLHF 先验碾压与语域污染（Prior Collapse）**
   - 给模型喂一句“简洁、自然、像真人”，信息量压不住模型极强的 RLHF 先验（对称排比、公关腔、强行总结）；反过来把几万字私密日记直接塞进上下文，又会把口头禅和无关话题带进工作邮件。
   - **Replica 的解法**：`quickstart` 抽取 **L1（句长/标点）+ L2（开篇/段落/收尾结构）+ L3（校准立场 vs 吹嘘词比例 + 个人闭类连接词差量）** 与 MMR 去重原声正例，并在编译前确定性切出 **20% 封存集（`holdout.json`）** 供离线核验；配合 `replica distill` 只保留“裸模型不会说、但你会说”的 Delta 规则。
2. **控制论问题：开环 Prompt 必然漂移，手工反馈活不过第一周**
   - 只靠 `SKILL.md` 口头提醒“别丢数字、别泄密、写完记得自检”，Agent 在短任务里经常跳步；把几十条禁用词塞进起草 Prompt 反而污染注意力；而要求用户每次手工建 `draft.md` / `final.md` 文件夹做复盘，现实里极少有人坚持。
   - **Replica 的解法**：生成与检查物理拆离（Stage 1 只见正例与场景切片，Stage 2 零模型确定性门禁）；在 Claude Code 中通过 **[`hooks/hooks.json`](hooks/hooks.json) 原生 `PostToolUse` Hook** 机械拦截外发草稿（非稿件代码文件零打扰，隐私词命中 `exit 2` 硬阻断）；反馈侧通过 **`replica learn --from-sessions`** 直接从你日常的 Claude Code / Codex 会话日志自动提取纠偏回合，把学习摩擦压到零。
3. **评测科学问题：人类真实感错觉与 Linter 假安全**
   - `ACL 2026`（`arXiv:2604.24444`）证实作者主观感受与实测风格贴合度相关性仅 $r = 0.244$；即使正则检测 0 命中，文本依然可能因为结构对称或事实丢失而穿帮。
   - **Replica 的解法**：双层公开评测——底层用 **`replica eval`** 锁定 `55` 份 SHA-256 样本（含 `9` 篇 2022 年前开源中文工程原文）卡死规则误报率；端到端用 **`replica arena`** 做三臂封存盲测（`bare_llm` vs `generic_humanizer` vs `replica`），同时给硬指标（数字/链接保留率、隐私零泄露率、封存集节奏距离）和打乱匿名的盲测选票与精确符号检验 $p$ 值。

---

## 打通两条割裂赛道：与主流开源方案的能力边界对照

开源社区长期分裂在两个孤岛：**无状态去 AI 味工具**洗词却忘掉你是谁并常丢指标（`Humanizer-zh#37` 实证），**人设/DNA 蒸馏工具**记住了人设却仍带 AI 腔（`writing-dna-skill#3` 实证）且缺发送前护栏。Replica 把两件事放进同一条零依赖确定性管线：

| 工程维度 | 无状态去 AI 味 Skill<br>(`humanizer` / `Humanizer-zh` / `stop-slop` / `shuorenhua`) | 人设与写作 DNA 蒸馏<br>(`nuwa-skill` / `distilly` / `writing-dna-skill`) | **Replica（本仓库）** |
|---|---|---|---|
| **多语域个人风格库 & 隐私分级切片** | 无（每次重贴背景） | 有（多为大段 Markdown，缺少场景/日程切片） | **内置**（`L1+L2+L3` + `.ics` 日程 + 默认剥离 `private` 块） |
| **发送前确定性门禁（零 LLM / `<50ms`）** | 多数靠 LLM 自查，少数带规则脚本 | 基本无（依赖 Prompt 自觉） | **内置**（AI 味 + 个人零命中词表 + `privacy.toml` fail-closed） |
| **改写后数字 / 链接 100% 守恒** | 仅极少数提供确定性校验 | 无 | **内置**（`verify-edit` 硬校验，丢数字直接打回重修） |
| **Agent Harness 机械强制（原生 Hook）** | 无（纯 Prompt Skill，短对话易跳过） | 无 | **内置**（Claude Code `PostToolUse` Hook，仅扫外发稿件） |
| **零摩擦反馈采集（免手工建对照目录）** | 无或需手工整理 | 多为手工追加或易截断脚本 | **内置**（`learn --from-sessions` 直挖 Claude Code / Codex 纠偏日志） |
| **公开基准 + 端到端三臂封存盲测** | `shuorenhua` 有盲测；多数无预大模型误报集 | `nuwa` 有封存盲测；无预大模型 Linter 基准 | **双层内置**（`55` 份 SHA-256 基准 `eval` + 三臂盲测 `arena`） |

---

## 公开实证基准（`replica eval`，55 份 SHA-256 锁定样本，CI 每次自动跑）

内置 [`benchmarks/`](benchmarks/README.md) 含 `9` 篇 2022 年前 MIT/Apache 开源中文工程原文（Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo）+ `15` 篇分场景基线 + `25` 篇 AI 味/泄密样本 + `6` 组改稿对照：

- **真实人类原文结构性误报率**：**`0.0%`**（`0/24`，CI 硬门槛 `<= 5.0%`）
- **AI 味与隐私泄密召回率**：**`100.0%`**（`25/25`，含中英双语句长标定与 17 条结构/套话规则）
- **改稿数字与链接守恒准确率**：**`100.0%`**（`6/6`）

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 进阶模式：无编码 Agent 时的独立 BYOK 命令行（OpenAI / DeepSeek / Anthropic / Ollama）

需要在脚本、定时任务或无 Coding Agent 环境里直接驱动自己配置的 BYOK 模型，可使用内置零依赖的 `replica draft`、`replica rewrite` 与 `replica arena`（自动执行「起草 → 门禁 → 定向修补重试」）：

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# 1. 10 秒零副作用完整演示（免 Key）
PYTHONPATH=src python3 -m replica demo

# 2. 不花 token 离线预览编译后的提示词与 3 臂盲测计划
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "约明天 15:30 过细节"
PYTHONPATH=src python3 -m replica arena --bundle examples/demo_replica --dry-run

# 3. 接自己的 BYOK Key（支持 OPENAI_API_KEY / DEEPSEEK_API_KEY / OPENROUTER_API_KEY / ANTHROPIC_API_KEY / 本地 Ollama）
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "告诉他明天 15:00 后有空，冷构建从 40 分钟降到 6 分钟"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt
PYTHONPATH=src python3 -m replica arena --bundle .replica --out-dir ./arena_run
```

也支持在本地 `.replica/llm.toml` 保存默认端点配置（只存 `api_key_env` 变量名，拒绝明文 `api_key`）；本地 Ollama（`http://localhost:11434/v1`）免 Key 且自动绕过本机系统代理。

---

## 诚实边界与隐私底线

- **不做 AI 检测器绕过洗稿**：不搞概率对抗或同义词替换，只管语言自然、数字链接不丢、语域不串台。
- **不把私密日记混进工作邮件**：`pack` 默认剥离所有 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块；`privacy.toml` 命中直接阻断输出并打码日志。
- **不夸大当前完成度**：`v0.4.0` 已落地 L1+L2+L3 测量、80/20 封存切分、三臂盲测工具、Claude Code Hook 与会话日志挖掘；跨多作者公开盲测排行榜、Codex/Cursor 原生 Hook 与 Stage-3 偏好微调导出仍在 [`ROADMAP.md`](ROADMAP.md) 中持续推进。

---

## 技术文档与研究底稿

| 文档 | 内容 |
|---|---|
| [`ROADMAP.md`](ROADMAP.md) | **红队视角 4 大短板长期路线图**（System-Under-Test 追问清单 + M0–M5 演进状态） |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | Agent Skill 完整触发规范与 Claude Code Hook 说明 |
| [`benchmarks/README.md`](benchmarks/README.md) | 2022 年前开源中文工程原文与多场景基准（`55` 份 SHA-256 锁定样本） |
| [`docs/product-thesis.md`](docs/product-thesis.md) | 双支柱设计哲学：去 AI 化（减法门禁）× 个人风格蒸馏（加法记忆） |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | 从 0 构建个人语言规范 Mask 方法论与双脑 Personal Critic |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | `13` 个主流去 AI 味开源项目代码拆解与反例记录 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | `6` 个声音/人设蒸馏仓库代码与 Issue 审计 |

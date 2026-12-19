<p align="center">
  <img src="docs/assets/banner.svg" alt="Replica — Agent-First Personal Voice Library Compiler & Deterministic Outbound Gate" width="100%"/>
</p>

<p align="center">
  <b>简体中文</b> · <a href="README.en.md">English</a> &nbsp;|&nbsp;
  <a href="https://github.com/iridyne/replica/actions/workflows/ci.yml"><img src="https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square" alt="Zero Dependencies"/></a>
  <a href="skills/replica/SKILL.md"><img src="https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square" alt="AgentSkills"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="MIT"/></a>
</p>

**把你的旧笔记和往来邮件编译成个人风格库，让 Claude Code / Codex / Cursor 按你的真实语气写稿——落盘前机械拦截 AI 套话、机翻病句、丢数字与隐私词。**

<p align="center">
  <img src="docs/assets/demo-review.gif" alt="Replica 真实终端演示：拦截丢数字、英文空洞动词与放行干净改稿" width="100%"/>
</p>

> 纯 Python 3.12+ 标准库零依赖，面向 Coding Agent 原生设计：本地 `.replica/` 编译多语域风格切片，内置 `Layer 0`（`80% ASD-STE100` + 中文反语病/反直译造词）与语料入库防自污染门禁，配合 `<50ms` 确定性检查与 Claude Code 原生 `PostToolUse` Hook 自动把关。
> **CI 基准**：`0/24` 2022 年前人类原文结构误报 · `25/25` AI 味/泄密召回 · `6/6` 改稿数字/链接守恒。

---

## 30 秒装进你的 AI Agent（第一顺位：Claude Code / Codex / Cursor）

装入 Agent 后直接用自然语言触发，无需手敲子命令。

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

原生支持 `.md` / `.txt` / Flomo·Notion `.html` / `.eml`·`.mbox` 邮件箱 / Telegram 等聊天导出 `.json` / `.jsonl`（支持 `--author-filter` 只抽自己发出的消息）：

| 你对 Agent 说 | Replica 自动在后台跑什么 |
|---|---|
| `用 replica 扫描 ./my-notes 帮我建好 .replica 风格库` | `quickstart` 编译 L1 节奏、L2 段落与开篇收尾结构、L3 立场校准与闭类连接词、零命中词表（`lexicon.json`）并自动切出 **20% 封存测试集（`holdout.json`）** |
| `跑一下 replica distill 提炼我的 L3 表达与决策差量` | 基于训练集输出 Delta-Only 提炼提示词（过滤掉“裸模型本来就会说”的废话），不偷看封存集 |
| `用我的口吻给 Alex 回条微信：下午 15:00 后有空，不要客套话` | `pack --scene sms` 筛选正例 → 起草 → `check --stdin --review --json` 检查并复核候选 |
| `从我本机的 Claude Code / Codex 会话里自动学习我打回过哪些 AI 表达` | `learn --from-sessions` 直接解析本机 JSONL 会话日志，零手工摩擦把你的真实纠偏抽成 `critiques.jsonl` 与规则补丁 |
| `用 replica score 给这封求职信和上一版改稿做信息论打分` | `score --before-text` 量化改稿前后的个人词表对数几率惊异度（bits/100字）、硬锚点/废话信噪比（SFR）与无锚空泛主张 |
| `用 replica status 检查你对我的风格到底学了多少、哪里还是盲区` | `status` 执行可审计 5 维诊断清单（0–100%）+ 封存集 Train→Holdout 泛化自检 + 分场景就绪矩阵与最低摩擦下一步建议 |
| `这封手改后的邮件才像我，学进 .replica` | `ingest --scene outreach --stdin` 先跑隐私与 `Layer 0`/反套话防污染校验，通过后原子升为金标准正例并增量更新 `lexicon.json` |
| `用 replica normative diff 检查这版简历改稿有没有把原稿改丢指标或改出机翻腔` | `normative diff` 对照原稿做零误报回归审计，拦截合并挤占、漏数字/技术栈、删“假说”夸大及新引入的机翻生造词/语病 |
| `用 replica arena 盲测裸模型、通用去 AI 味和 Replica 谁更好` | 同台跑 3 路对比，客观算数字留存率、隐私零泄露率、留出集节奏距离，生成随机打乱的匿名选票并算精确二项检验 $p$ 值 |

---

## 哪些地方应该改，哪些应该保留？（局部复核与诚实边界）

原稿写着「故障不是磁盘满了，而是权限不足」。删掉前半句会丢掉已排除的原因。Replica 会标出这处对比，让写作助手结合上下文判断。假如改稿把「耗时 6 分钟」改成「耗时下降」，程序会报告丢失的数字和单位。

```bash
PYTHONPATH=src python3 -m replica check --review --text '故障不是磁盘满了，而是权限不足。'
PYTHONPATH=src python3 -m replica check --review --before original.md revised.md
```

`--review` 会拦截隐私、明确缺陷、已知中文语病和机翻造词。提供原稿时，它还会检查数字、链接、代码和新增的套式表达，并列出改动。程序只定位语义候选，当前会话负责判断。句长和标点只供观察，比喻默认保留。独立 `draft` 和 `rewrite` 默认不为普通风格建议重试。需要任何建议都返回失败时，单独使用 `check --strict`。

信息密度、个人用词和规则命中各有用途。它们不能判断作者身份，也不能预测你是否愿意直接发送。[一次作者盲测](docs/research/normative-phase3-human-eval.md)中，Replica 只预测对了 10 次选择中的 6 次。

### 只改必要的地方

已有成稿时，可以让写作助手只提局部修改。下面的计划会删除开场白，保留事实限定：

```json
{"edits":[{"line":1,"old":"先说明一下，","new":"","reason":"后文已说明测试范围"}]}
```

```bash
# 把上面的 JSON 保存为 plan.json。只在本机应用，不覆盖原稿。
PYTHONPATH=src python3 -m replica check --text '先说明一下，线上还没测。' --edits plan.json --json
# 已配置模型时，让模型提议修改。该命令会将原稿发给所选模型。
PYTHONPATH=src python3 -m replica rewrite article.md --scene general --minimal --json --out revised.md
```

行号从 1 开始。原文片段必须在该行唯一，且各项不能重叠。`applied` 列出已采用的修改和理由；`retained` 列出有风险、保留原样的行。`text` 是候选全文。数字变动、命中受保护的格式、部分限定或责任归属发生变化时，整行不改。局部检查不能发现所有语义变化，定稿仍需核对事实。[270 篇实验、失误和复算方法](docs/research/writing-utility.md)。

---

## 系统架构与闭环设计（如何从语料到确定性外发）

Replica 把 **隐性品味提取（P0） → 风格编译与启发式量化（P1） → 两阶段解耦执行与门禁（P2） → 封存自检、诊断与回流飞轮（P3）** 收拢为纯 Python 标准库零依赖闭环（完整设计说明见 [`docs/architecture-formal.md`](docs/architecture-formal.md)，真实踩坑演进录见 [`docs/dogfooding-log.md`](docs/dogfooding-log.md)，可编辑 D2 源码见 [`docs/assets/architecture-flow.d2`](docs/assets/architecture-flow.d2)）：

<p align="center">
  <img src="docs/assets/architecture-concept.svg" alt="Replica 系统架构与确定性闭环图" width="100%"/>
</p>

## 为什么现有工具都只解决了一半？（第一性原理拆解）

市面上围绕“让 AI 像人一样写作”的工具几乎全踩在三个底层问题上——如果只换 Prompt 写法，这三个问题在原理上解不掉：

1. **信息论问题：RLHF 先验碾压、外来词惊异度与语域污染（Prior Collapse）**
   - 给模型喂一句“简洁、自然、像真人”，信息量压不住模型极强的 RLHF 先验（对称排比、公关腔、强行总结）；反过来把几万字私密日记直接塞进上下文，又会把口头禅和无关话题带进工作邮件。真正决定一封自荐信或简历成败的，往往是**某几个本人从不用的 AI 词藻**和**缺少外部锚点的空洞自吹**。
   - **Replica 的数学解法**：
     - **Dirichlet 平滑个人对数几率惊异度（`replica score`）**：对草稿里每个候选词计算 $\delta(w) = \log_2 \frac{r_{\text{AI}}(w)+\alpha}{r_{\text{author}}(w)+\alpha}$（同按每万字归一化），把“这个词是不是 AI 硬塞给你的外来语”量化成比特数（如本人语料 0 命中的 `收口` 记 `+3.70 bits`，而本人高频真用的词记 `0 bits` 绝不误杀）；
     - **可验证锚点信噪比（`SFR`）与无锚自吹检测**：量化可核验硬锚点（PR 编号、URL、带单位指标、具体技术栈）与零信息吹嘘词的比值，机械揪出“三道守卫 / 独立打造中台”这类无外部参照系的自造黑话；
     - **L1 + L2 + L3 风格指纹 + 20% 封存切分（`holdout.json`）**：同步抽取句长标点、开篇收尾结构、校准立场与闭类连接词差量，并配合 `replica distill` 只留“裸模型不会说、但你会说”的 Delta 规则。
2. **控制论问题：开环 Prompt 必然漂移，手工反馈活不过第一周**
   - 只靠 `SKILL.md` 口头提醒“别丢数字、别泄密、写完记得自检”，Agent 在短任务里经常跳步；把几十条禁用词塞进起草 Prompt 反而污染注意力；而要求用户每次手工建 `draft.md` / `final.md` 文件夹做复盘，现实里极少有人坚持。
   - **Replica 的解法**：生成与检查物理拆离（Stage 1 注入正例切片与 **`80% ASD-STE100` + 中文反语病/反直译造词底线**，Stage 2 零模型确定性把关）；在 Claude Code 中通过 **[`hooks/hooks.json`](hooks/hooks.json) 原生 `PostToolUse` Hook** 自动检查外发草稿与 `.typ` 简历文件（非稿件代码文件零打扰，隐私词命中 `exit 2` 硬阻断，并拦截 `针对…缺宾语`、`提案试运行` 主谓错位与 `差异评论/API 契约/确认卡点` 等机翻造词）；反馈侧通过 **`replica learn --from-sessions`** 直接从日常 Claude Code / Codex 会话日志自动提取语风与语病纠偏回合，把学习摩擦压到零。
3. **评测科学问题：人类真实感错觉与 Linter 假安全**
   - `ACL 2026`（`arXiv:2604.24444`）证实作者主观感受与实测风格贴合度相关性仅 $r = 0.244$；即使正则检测 0 命中，文本依然可能因为结构对称、二阶机翻造词或事实丢失而穿帮。
   - **Replica 的解法**：双层公开评测——底层用 **`replica eval`** 以 `55` 份固定基准样本（含 `9` 篇 2022 年前开源中文工程原文）卡死规则误报率；改稿侧用 **`replica normative diff`** 做对照原稿零误报回归校验；端到端用 **`replica arena`** 做三臂盲测（`bare_llm` vs `generic_humanizer` vs `replica`），同时给硬指标（数字/链接保留率、隐私零泄露率、留出集节奏距离）和打乱匿名的盲测选票与精确符号检验 $p$ 值。

---

## 打通两条割裂赛道：与主流开源方案的能力边界对照

开源社区长期分裂在两个孤岛：**无状态去 AI 味工具**洗词却忘掉你是谁并常丢指标（`Humanizer-zh#37` 实证），**人设/DNA 蒸馏工具**记住了人设却仍带 AI 腔（`writing-dna-skill#3` 实证）且缺发送前护栏。Replica 把两件事放进同一条零依赖确定性管线：

| 工程维度 | 无状态去 AI 味 Skill<br>(`humanizer` / `Humanizer-zh` / `stop-slop` / `shuorenhua`) | 人设与写作 DNA 蒸馏<br>(`nuwa-skill` / `distilly` / `writing-dna-skill`) | **Replica（本仓库）** |
|---|---|---|---|
| **多语域个人风格库 & 隐私分级切片** | 无（每次重贴背景） | 有（多为大段 Markdown，缺少场景切片） | **内置**（`L1+L2+L3` + Casualness 隔离 + 默认剥离 `private` 块） |
| **发送前确定性门禁（零 LLM / `<50ms`）** | 多数靠 LLM 自查，少数带规则脚本 | 基本无（依赖 Prompt 自觉） | **内置**（AI 味 + 个人零命中词表 + `privacy.toml` fail-closed） |
| **改写后数字 / 链接与二阶机翻校验** | 仅极少数提供确定性校验 | 无 | **内置**（`verify-edit` + `normative diff`，丢数字或改出机翻病句直接打回） |
| **Agent Harness 机械强制（原生 Hook）** | 无（纯 Prompt Skill，短对话易跳过） | 无 | **内置**（Claude Code `PostToolUse` Hook，仅扫外发稿件与 `.typ` 简历） |
| **零摩擦反馈采集 & 语料防自污染** | 无或需手工整理 | 多为手工追加或易截断脚本 | **内置**（`learn --from-sessions` + `ingest`/`lexicon` 自动隔离 AI 脏稿） |
| **公开基准 + 端到端三臂盲测** | `shuorenhua` 有盲测；多数无预大模型误报集 | `nuwa` 有留出盲测；无预大模型 Linter 基准 | **双层内置**（`55` 份 2022 年前人类对照基准 `eval` + 三臂盲测 `arena`） |

---

## 公开实证基准（`replica eval`，55 份 2022 年前人类对照与反例样本，CI 每次自动跑）

内置 [`benchmarks/`](benchmarks/README.md) 含 `9` 篇 2022 年前 MIT/Apache 开源中文工程原文（Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo）+ `15` 篇分场景基线 + `25` 篇 AI 味/泄密样本 + `6` 组改稿对照：

- **真实人类原文结构性误报率**：**`0.0%`**（`0/24`，CI 硬门槛 `<= 5.0%`）
- **AI 味、机翻病句与隐私泄密召回率**：**`100.0%`**（`25/25`，覆盖 `Layer 0` 双语语法/反机翻与 23 条结构规则）
- **改稿数字与链接守恒准确率**：**`100.0%`**（`6/6`）

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 如何验证改稿是否有用

**比较规则。** 用 `PYTHONPATH=src python3 benchmarks/paired_rules.py benchmarks/normative_matched_20.json` 检查已有的 20 对受控样本。自有语料请提供 JSON 数组，每行包含 `id, author, scene, model, human, generated`。用匿名作者编号，同一原稿跨模型共用 ID。先核对事实、任务和篇幅，再分作者、场景、模型比较仅原稿命中、仅生成稿命中、两边命中和均未命中的篇数。不要把合成样本当作真实作者调查。

**比较成稿。** 在 [任务文件](examples/arena_tasks.json) 每题加入 `outputs`，用相同的一组名称映射到真实成稿，必须包含 `replica`。可对比裸模型、仅给作者例文、独立运行 Lieflat 后的结果、原版 Replica 与复核版。不要把通用提示词当作 Lieflat。使用相同事实和模型，分开保存各模型的任务文件。`PYTHONPATH=src python3 -m replica arena tasks.json --out-dir votes` 会离线打乱选项，不再调用模型。只把 `blind_ballot.md` 给评审。

评审用 `{"A1":{"pick":"B","send":["A","B"]}}` 分别记录首选和所有无需修改就能发送的版本。`send: []` 表示全部要改，省略表示未评。运行 `PYTHONPATH=src python3 -m replica arena --score-votes votes.json --key votes/blind_key.json`。直接发送率只统计填写了 `send` 的题。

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

- **不做 AI 检测器对抗洗稿**：聚焦贴合本人真实语域与表达习惯，不做概率检测器绕过或同义词替换。
- **不把私密日记混进工作邮件**：`pack` 默认剥离所有 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块；`privacy.toml` 命中直接阻断输出并打码日志。
- **诚实标明当前能力边界**：确定性门禁聚焦词法、句法节奏、数字/链接守恒与隐私阻断；固定启发式先验词表的覆盖上限、防刻意刷分校验、尚未公开的多作者真实 BYOK `arena` 盲测榜单，以及风格层之外的 STAR 内容深度，均透明记录在 [`docs/dogfooding-log.md`](docs/dogfooding-log.md) 与 [`ROADMAP.md`](ROADMAP.md)。

---

## 技术文档与研究底稿

| 文档 | 内容 |
|---|---|
| [`docs/dogfooding-log.md`](docs/dogfooding-log.md) | **真实自用翻车与演进实录**（5 次真实系统翻车 → 根因定位 → 架构重构 → 仍未解决的诚实边界） |
| [`docs/architecture-formal.md`](docs/architecture-formal.md) | **系统构想与底层设计剖析**（四支柱闭环、输入介质/输出 Casualness 矩阵、公开可复现分离度与启发式边界） |
| [`ROADMAP.md`](ROADMAP.md) | **红队视角短板长期路线图**（System-Under-Test 追问清单 + M0–M5 演进状态） |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | Agent Skill 完整触发规范与 Claude Code Hook 说明 |
| [`benchmarks/README.md`](benchmarks/README.md) | 2022 年前开源中文工程原文与多场景对照基准（`55` 份固定样本） |
| [`docs/research/normative-phase3-human-eval.md`](docs/research/normative-phase3-human-eval.md) | **真人 10+10 盲测与 Layer 0（80% ASD-STE100 + 反机翻/反语病）实证报告** |
| [`docs/product-thesis.md`](docs/product-thesis.md) | 双支柱设计哲学：去 AI 化（减法门禁）× 个人风格蒸馏（加法记忆） |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | 从 0 构建个人语言规范 Mask 方法论与双脑 Personal Critic |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | `13` 个主流去 AI 味开源项目代码拆解与反例记录 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | `6` 个声音/人设蒸馏仓库代码与 Issue 审计 |

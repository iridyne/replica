# Replica

简体中文 | [English](README.en.md)

[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![BYOK Ready](https://img.shields.io/badge/LLM-BYOK%20OpenAI%20%7C%20Anthropic%20%7C%20Ollama-111827?style=flat-square)](#3-步上手收集语料--编译风格库--byok-输出)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Compatible-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**开源、零外部依赖的个人语料风格库编译器与 BYOK 大模型写作门禁：把你自己的笔记、邮件和文档喂给 Replica，几秒钟编出纯文本个人风格库（`.replica/`），直接驱动你自配的 BYOK 大模型（OpenAI / DeepSeek / OpenRouter / Anthropic / Ollama，或接入 Claude Code / Codex / Cursor）按你的语气和节奏输出，并在输出前自动完成去 AI 味、个人词表、隐私拦截与数字/链接守恒修复。**

> 开源仓库只包含**方法论、零依赖编译器与 BYOK 执行引擎、合成演示样本和公开基准**，绝不预装任何个人真实语料或隐私数据——每个用户都在本地 `.replica/` 中用自己的语料从 0 建立并完全掌控自己的风格库。

---

## 3 步上手：收集语料 → 编译风格库 → BYOK 输出

只需 Python `3.12+`，零 `pip` 第三方依赖：

### 第 1 步：收集你自己的历史语料

把你平时真实写过的文本放进一个本地目录（如 `./my-notes`），原生支持以下格式：
- `.md` / `.txt`（Obsidian 笔记、博客、周报、邮件正文，自动剥离 YAML Frontmatter 和邮件头）
- `.html` / `.htm`（Flomo / Notion 导出的笔记 HTML，原生解析嵌套 `div.content` 卡片）
- `.eml`（Apple Mail / Thunderbird / Gmail 导出的真实已发邮件）
- `.jsonl`（每行含 `text` / `final` / `original` 字段的聊天或写作导出）

### 第 2 步：一行命令编译你的个人风格库（`.replica/`）

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# 先跑 10 秒零副作用完整演示（使用合成样本）
PYTHONPATH=src python3 -m replica demo

# 用你自己的语料目录一键编译 .replica/ 风格库（生成声纹基线、原声正例、零命中词表与记忆模板）
PYTHONPATH=src python3 -m replica quickstart ./my-notes --out .replica
```

### 第 3 步：两种方式驱动你的 BYOK 大模型按你的语气输出

#### 方式 A：独立 BYOK CLI（直接接入 OpenAI / DeepSeek / OpenRouter / Anthropic / 本地 Ollama）

`replica draft` 与 `replica rewrite` 纯标准库实现，自动执行 **「场景切片 + 正例起草 → 确定性去 AI 味/隐私/事实门禁 → 仅针对命中片段自动修补重试」**：

```bash
# 0. 不花钱先预览编出来的提示词（--dry-run 离线检查，不发任何请求）
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "告诉他明天 15:00 后有空，冷构建从 40 分钟降到 6 分钟"

# 1. OpenAI / DeepSeek / OpenRouter / Kimi 等任意 OpenAI 兼容接口（BYOK）
export DEEPSEEK_API_KEY="sk-..."   # 也支持 OPENAI_API_KEY / OPENROUTER_API_KEY / REPLICA_API_KEY
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "告诉他明天 15:00 后有空，冷构建从 40 分钟降到 6 分钟"

# 2. Anthropic Claude（BYOK）
export ANTHROPIC_API_KEY="sk-ant-..."
PYTHONPATH=src python3 -m replica rewrite --scene email draft.txt --instruction "改成我平时的直白口吻，保留所有数字和链接"

# 3. 本地 Ollama / vLLM（免 Key，且自动绕过本机系统代理）
PYTHONPATH=src python3 -m replica draft --base-url http://localhost:11434/v1 --model qwen2.5:14b --scene sms --to Alex "明天 15:30 过一下接口细节"
```

也可以在本地 `.replica/llm.toml` 里保存默认模型配置（**只存环境变量名 `api_key_env`，拒绝在文件里写明文 Key**）：

```toml
[llm]
provider = "openai"                      # "openai" (兼容 DeepSeek/OpenRouter/Ollama) 或 "anthropic"
base_url = "https://api.deepseek.com/v1"
model = "deepseek-chat"
api_key_env = "DEEPSEEK_API_KEY"         # 从环境变量读取，绝不落盘明文密钥
temperature = 0.4
```

#### 方式 B：作为原生 Agent Skill 装进 Claude Code / Codex / Cursor

```bash
npx skills add https://github.com/iridyne/replica
```

装好后直接用自然语言调用，让宿主 Coding Agent 用它自己配好的模型跑完 `pack -> draft -> check`：

```text
用 replica 扫描 ./my-notes 帮我初始化 .replica 风格库
用我的口吻给 Alex 回条微信：下午 15:00 后有空，不要客套话
读 examples/demo_calendar.ics 找出今天的会议冲突，帮我用我的口吻写一封改期邮件
从 ./my-edits 里的 draft/final 改稿对比，总结我平时删掉的 AI 套话并更新规则
```

---

## 10 秒对比：同样是「周四约改期 + 同步项目进展」

| 方案 | 实际输出效果 | 核心差距 |
|---|---|---|
| **裸大模型直出** | *“您好！值得注意的是，我们持续赋能构建闭环……明天全天期待沟通，顺颂商祺！”* | 堆满 AI 套话、不知道对方和你很熟、也不知道你上午有会。 |
| **普通去 AI 味 Prompt** | *“我最近在优化构建脚本，如果明天方便可以聊聊。”* | 口吻干净了，但忘掉你的 `40m -> 6m` 真实指标，也忘了你的日历冲突，每次都得手动重贴背景。 |
| **Replica 风格库 + BYOK 门禁** | *“Alex，明早 10 点有冲突，15:00 后我有整块空闲。构建管线加完清单校验后冷构建排查从 40m 降到 6m，你看 15:30 过一下细节？”* | `pack` 先抽对象关系、项目指标与 `.ics` 空档并剥离私密段落，BYOK 起草后经 `lint` + `privacy.toml` + `lexicon.json` + `verify-edit` 硬门禁自动把关。 |

---

## 核心命令与日常场景

| 能力 | 一行 CLI（可复现） |
|---|---|
| **编译风格库 (`quickstart`)** | `PYTHONPATH=src python3 -m replica quickstart ./my-notes --out .replica` |
| **BYOK 直接起草 (`draft`)** | `PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "同步进度并约改期"` |
| **BYOK 改写洗稿 (`rewrite`)** | `PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt` |
| **场景切片 (`pack`)** | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene calendar --ics examples/demo_calendar.ics` |
| **原子自检 (`check`)** | `printf "明早 10 点有冲突，下午 15:00 后有空。" \| PYTHONPATH=src python3 -m replica check --scene sms --strict --json --stdin` |
| **改稿反哺规则 (`learn`)** | `PYTHONPATH=src python3 -m replica learn --from-pairs examples/demo_pairs` |
| **审稿判例 (`critique`)** | `PYTHONPATH=src python3 -m replica critique add --category voice --reason "口吻太紧绷" --scene email` |
| **实测基准 (`eval`)** | `PYTHONPATH=src python3 -m replica eval` |

---

## 公开实证基准（`replica eval`，55 份 SHA-256 锁定样本）

仓库内置 [`benchmarks/`](benchmarks/README.md) 公开基准，包含 **`9` 篇 2022 年前真实开源中文工程原文**（Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo，锁定 commit SHA 与 MIT/Apache 许可）、**`15` 篇分语域干净基线**、**`25` 篇 AI 味/泄密负样本**与 **`6` 组改稿数字守恒对照**：

- **真实人类结构性误报率**：**`0.0%`**（`0/24`，硬门限 `<= 5.0%`）
- **未标定全局严格误报率（含 L1 标点密度）**：**`16.7%`**（`4/24`，引入小样本底限后由 `25.0%` 降至 `16.7%`）
- **AI 味与隐私泄密召回率**：**`100.0%`**（`25/25`，覆盖中英文双语句长标定与 17 条结构/套话规则）
- **改稿数字与链接守恒准确率**：**`100.0%`**（`6/6`）

```bash
# 跑完整锁定基准（自动核验全部 55 个文件 SHA-256）
PYTHONPATH=src python3 -m replica eval

# 用你自己的真实历史语料目录实测误报率
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 为什么做成四层可执行的 `.replica/` 架构

市面上方法分别停在半路：**个人克隆模板**没有发送前隐私门禁和去 AI 味校验，**纯去 AI 味工具**无状态、记不住你是谁和你的真实指标，**长禁词表提示词**会污染起草阶段注意力。Replica 用前加后减的两阶段流水线把四件事合在一起：

```mermaid
flowchart TD
    A["个人语料 (.md/.txt/.html/.eml/.jsonl) + 改稿记录"] --> B["Layer 1: 个人风格库 (.replica/)<br/>quickstart / init --bundle"]
    B --> C["Layer 2: 场景与受众切片 (replica pack)<br/>自动剥离 private 段 + 匹配对象/项目/.ics 空档"]
    C --> D["BYOK 大模型 / 宿主 Agent 起草<br/>(Stage 1 仅喂纯净正例与对口背景，不塞禁词表)"]
    D --> E["Layer 3: 零模型确定性门禁<br/>lint + privacy.toml + lexicon.json + verify-edit"]
    E -- "命中隐私泄密 / AI 味 / 丢数字 -> 定向修补重试" --> D
    E -- "放行" --> F["可直接外发的成稿"]
    F --> G["Layer 4: 改稿差分解构 (replica learn & critique)<br/>从 pairs / git diff / 判例账本反哺规则"]
```

`.replica/` 目录全部是人类可读、可 Git 管理的纯文本文件：

```text
.replica/
├── identity.md        # 身份锚点（用 <!-- visibility: public|work|private --> 严格隔离）
├── voice-card.md      # 计量基线 + MMR 去重挑选的 3-5 段原声正例
├── replica.toml       # 分语域标点阈值（general/notes/email/sms/speech）与自学习禁用词
├── lexicon.json       # 从个人语料编译的零命中 AI 行话索引（仅存词频计数，零原文）
├── critiques.jsonl    # 主观品味判例账本（substance/structure/voice，驱动独立冷审稿）
├── privacy.toml       # 发送前硬拦截词表与正则（命中即阻断输出并打码日志）
├── llm.toml           # 可选 BYOK 默认配置（只存 api_key_env 变量名，拒收明文密钥）
└── memory/
    ├── projects.md    # 问题 -> 机制 -> 已核验指标（支持 topic 关键词精准切片）
    ├── people.md      # 对象关系、称呼习惯与沟通禁忌
    └── prefs.toml     # 工作时段、会议缓冲（buffer_minutes）与专注保护时段
```

---

## 边界声明（Non-Goals）与隐私保证

- **不绕过 AI 检测器**：不做概率对抗或同义词洗稿，所有规则围绕**事实与数字守恒、结构清晰、语域不串台、个人隐私不外泄**建立。
- **不把日记混入正式邮件**：`pack` 默认剥离所有 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块，`init` 在发现 `80%` 以上语料为随笔时自动告警。
- **密钥与个人数据绝不入库**：`.gitignore` 默认屏蔽 `raw-corpus/`、`private/`、`.replica/` 与 `*.jsonl`；`llm.toml` 拒绝明文 `api_key`；仓库内 `examples/` 均为合成数据。

---

## 调研底稿与技术文档索引

| 文档 | 内容说明 |
|---|---|
| [`docs/product-thesis.md`](docs/product-thesis.md) | **产品总纲与双支柱定位**：去 AI 化（De-AI / Anti-Slop）× 个人拟真与蒸馏（Personal Fidelity & Distillation） |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | **从 0 构建个人语言规范性 Mask 方法论**：三条去 AI 味金方法、语域去混杂与双脑 Personal Critic（`lexicon.json` + `critiques.jsonl`） |
| [`benchmarks/README.md`](benchmarks/README.md) | 2022 年前真实中文开源语料与多场景基准（`55` 份 SHA-256 锁定样本与 `replica eval`） |
| [`docs/research/second-identity-instantiation.md`](docs/research/second-identity-instantiation.md) | 4 层可执行个人副本架构规格与市场主流方案对照 |
| [`ROADMAP.md`](ROADMAP.md) | 项目定位、五项原创机制及 M0–M4 演进里程碑 |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | 兼容 Claude Code / Codex / Cursor 的标准 Agent Skill 定义 |
| [`docs/research/architecture.md`](docs/research/architecture.md) | Stage-1 正向语声规范、Stage-2 门禁体系与条件微调升级阈值 |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | `13` 个去 AI 味开源项目代码拆解、机制 `E01–E11` 与反例记录 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | `6` 个写作/人设蒸馏仓库的代码与 Issue 级审计 |
| [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md) | 中文去 AI 味实战基准与标点量化标定 |
| [`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) | 2023–2026 学术蒸馏与风格迁移论文一手摘录 |

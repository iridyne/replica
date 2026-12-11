# Replica

简体中文 | [English](README.en.md)

[![CI](https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg)](https://github.com/iridyne/replica/actions/workflows/ci.yml)
[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**把你自己的笔记和旧邮件喂给 AI Agent，让 Claude Code / Codex / Cursor（或你自配的 BYOK 模型）用你的语气说话。删掉 AI 套话，但数字、链接、对象关系和日程原样保留。**

> 零第三方依赖（纯 Python 3.12+ 标准库），专为 AI Agent Harness 设计。开源仓库只包含方法论、确定性门禁、合成演示样本与公开基准，绝不预装任何个人语料或隐私数据——你在本地 `.replica/` 里用自己的历史文本 10 秒建好风格库，全程归自己掌控。

---

## 10 秒看懂差别：同样是「周四约改期 + 同步项目进展」

| 方案 | 实际输出 | 问题在哪 |
|---|---|---|
| **裸大模型直出** | *“您好！值得注意的是，我们持续赋能构建闭环……明天全天期待沟通，顺颂商祺！”* | 堆满 AI 套话、不知道对方和你很熟、也不知道你明早 10 点有会。 |
| **普通去 AI 味 Prompt** | *“我最近在优化构建脚本，如果明天方便可以聊聊。”* | 词洗干净了，但顺手把 `40m -> 6m` 的真实指标和日程冲突全洗没了。 |
| **Replica + 你的 Agent** | *“Alex，明早 10 点有冲突，15:00 后我有整块空闲。构建管线加完清单校验后冷构建排查从 40m 降到 6m，你看 15:30 过一下细节？”* | Agent 先抽你的原声正例、对象关系、真实指标与 `.ics` 空档（自动剥离隐私段落），起草后再过零模型硬门禁拦截 AI 腔、隐私泄密和丢数字。 |

---

## 30 秒装进你的 AI Agent（第一顺位：Claude Code / Codex / Cursor）

你不需要背任何命令行参数——**装好 Skill 后，一切交给你的 Coding Agent 自动执行**。

### 1. 安装（三选一）

**最省事：直接把这句发给你的 Claude Code / Codex / Cursor**

```text
帮我安装这个 skill：https://github.com/iridyne/replica
```

**或一行命令装入全部支持 AgentSkills 的工具**

```bash
npx skills add https://github.com/iridyne/replica
```

**或在 Claude Code 内通过插件市场安装**

```text
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

### 2. 把你自己的语料目录交给 Agent，一句话直接用

把你平时写过的笔记、邮件或文档放进本地文件夹（原生支持 `.md` / `.txt` / Flomo·Notion `.html` / `.eml` 已发邮件 / `.jsonl`），然后直接在对话框发自然语言指令：

| 你对 Agent 说 | Agent 自动在后台完成 |
|---|---|
| `用 replica 扫描 ./my-notes 帮我建好 .replica 个人风格库` | 运行 `quickstart` 提取你的句长/标点基线、MMR 原声正例、零命中 AI 行话表（`lexicon.json`）与隔离模板 |
| `用我的口吻给 Alex 回条微信：下午 15:00 后有空，不要客套话` | `pack --scene sms` 切片 → 宿主 Agent 起草 → `check --stdin --strict --json` 门禁自检通过后再发给你 |
| `读 schedule.ics 避开冲突，用我的口吻给 Alex 写封改期邮件` | 解析 `.ics` 空档与项目指标 → 剥离 `private` 块 → 强制 `verify-edit` 保全所有数字与链接 |
| `从 ./my-edits 的改稿对比里学一下我平时删掉哪些词` | `learn --from-pairs`（或 `--from-git`）抽取出你反复删掉的表达，生成 `replica.toml` 补丁 |

---

## 实证基准：不是拍脑袋禁词表（`55` 份 SHA-256 锁定样本，CI 每次自动核验）

仓库内置 [`benchmarks/`](benchmarks/README.md) 公开基准，拿 **`9` 篇 2022 年前开源中文工程原文**（Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo，锁定 commit SHA 与许可）+ **`15` 篇分场景干净基线** + **`25` 篇 AI 味/泄密负样本** + **`6` 组改稿对照**实测：

- **真实人类原文结构性误报率**：**`0.0%`**（`0/24`，CI 硬门槛 `<= 5.0%`）
- **AI 味与隐私泄密召回率**：**`100.0%`**（`25/25`，含中英文双语句长标定与 17 条结构/套话规则）
- **改稿数字与链接守恒准确率**：**`100.0%`**（`6/6`）

```bash
# 本地复现完整 55 份 SHA-256 基准，或直接拿你自己的笔记目录测误报率
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 为什么这套方案能稳住语气又不丢事实

```mermaid
flowchart TD
    A["你的历史语料 (.md/.txt/.html/.eml/.jsonl)"] --> B["Layer 1: 本地纯文本风格库 (.replica/)<br/>voice-card · replica.toml · lexicon.json · privacy.toml"]
    B --> C["Layer 2: 场景切片 (pack)<br/>按 sms/email/speech/calendar 切片并剥离 private 段"]
    C --> D["你的 AI Agent / BYOK 模型起草<br/>(Stage 1 只喂纯净原声正例，不塞长禁词表污染注意力)"]
    D --> E["Layer 3: 零模型确定性门禁 (check)<br/>AI 味 + 个人零命中词表 + 隐私硬拦截 + 数字/链接守恒"]
    E -- "命中问题 -> 只回喂报错行精准修补" --> D
    E -- "全部通过" --> F["可直接发出去的成稿"]
    F --> G["Layer 4: 改稿自动反哺 (learn & critique)<br/>从 pairs / git diff / 判例账本持续校准"]
```

---

## 进阶用法：无编码 Agent 时的独立 BYOK 命令行（OpenAI / DeepSeek / Anthropic / Ollama）

如果你要在脚本、定时任务或没有 Coding Agent 的环境里，直接用自己配置的 BYOK 模型按你的风格库出稿，内置了零依赖的 `replica draft` 和 `replica rewrite`（支持任意 OpenAI 兼容接口、Anthropic 与本地 Ollama，自动完成门禁与定向修补重试）：

```bash
# 10 秒零副作用全流程体验（无需 API Key）
git clone https://github.com/iridyne/replica.git && cd replica
PYTHONPATH=src python3 -m replica demo

# 不花 token 离线预览编出来的提示词（--dry-run）
PYTHONPATH=src python3 -m replica draft --bundle examples/demo_replica --scene email --to Alex --topic Cache --dry-run "约明天 15:30 过细节"

# 接你自己的 BYOK Key 直接出稿或改写（也支持 OPENAI_API_KEY / OPENROUTER_API_KEY / ANTHROPIC_API_KEY）
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "告诉他明天 15:00 后有空，冷构建从 40 分钟降到 6 分钟"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt

# 本地 Ollama / vLLM（免 Key，自动绕过本机代理）
PYTHONPATH=src python3 -m replica draft --base-url http://localhost:11434/v1 --model qwen2.5:14b --scene sms --to Alex "明天 15:30 行吗"
```

也可在 `.replica/llm.toml` 保存默认 BYOK 端点（只存环境变量名 `api_key_env`，硬拒绝明文密钥）。

---

## 诚实边界与隐私底线

- **不做 AI 检测器绕过洗稿**：不搞概率对抗或同义词替换，只管语言自然、数字链接不丢、语域不串台。
- **不把私密日记混进工作邮件**：`pack` 默认剥离所有 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块；`privacy.toml` 命中敏感词直接阻断输出并打码日志。
- **个人语料与密钥绝不入库**：`.gitignore` 默认屏蔽 `.replica/`、`raw-corpus/`、`private/` 与 `*.jsonl`；所有示例文件均为合成数据。

---

## 技术文档与研究底稿

| 文档 | 内容 |
|---|---|
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | 面向 Claude Code / Codex / Cursor 的 Agent Skill 完整触发规范 |
| [`benchmarks/README.md`](benchmarks/README.md) | 2022 年前开源中文工程原文与多场景评测基准（`55` 份 SHA-256 锁定样本） |
| [`docs/product-thesis.md`](docs/product-thesis.md) | 双支柱设计哲学：去 AI 化（减法门禁）× 个人风格蒸馏（加法记忆） |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | 个人语言规范 Mask 方法论、语域去混杂与双脑 Personal Critic |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | `13` 个主流去 AI 味开源项目代码拆解与反例记录 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | `6` 个声音/人设蒸馏仓库代码与 Issue 审计 |
| [`ROADMAP.md`](ROADMAP.md) | 五项核心机制与 M0–M4 演进里程碑 |

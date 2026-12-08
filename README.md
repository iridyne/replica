# Replica

简体中文 | [English](README.en.md)

[![Python >=3.12](https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square)](pyproject.toml)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Compatible-6f42c1?style=flat-square)](skills/replica/SKILL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

**零外部依赖的个人语言规范性 Mask 编译器与发送前门禁：提供一套人人可从 0 上手的方法论与工具链，只要喂入你自己的历史语料并配合少量真实改稿，就能编译出专属于你的个人语言规范 Mask 与审稿门禁。**

> 开源仓库只分享**方法、编译器引擎、合成演示样本与公开基准**，绝不预装任何个人真实语料、私人判例或商业机密——每个用户都在自己本地 `.replica/` 里从 0 训练并掌控自己的 Mask。

---

## 一句话 / 一行命令立刻用

### 方式 A：直接对 Claude Code / Codex / Cursor / DSH 说一句话（零命令行门槛）

先把技能装进你的 Coding Agent：

```bash
npx skills add https://github.com/iridyne/replica
```

或者干脆直接把这句贴进对话框：

```text
帮我安装这个 skill：https://github.com/iridyne/replica
```

装好之后，日常只要发一行自然语言提示词即可自动跑完「读取背景 -> 起草 -> 过隐私/事实/AI味门禁」：

```text
用 replica 扫描 ./my-notes 帮我初始化 .replica 个人包
用我的口吻给 Alex 回条微信：下午 15:00 后有空，不要客套话
读 examples/demo_calendar.ics 找出今天的会议冲突，帮我用我的口吻写一封改期邮件
从 ./my-edits 里的 draft/final 改稿对比，总结我平时删掉的 AI 套话并更新规则
```

### 方式 B：终端一行命令 10 秒跑通全流程

只需 Python `3.12+`，零 `pip` 第三方依赖：

```bash
# 1. 10 秒零副作用体验完整 4 层流程（自动演示日程冲突、隐私拦截、防丢失数字与改稿学习）
git clone https://github.com/iridyne/replica.git && cd replica && PYTHONPATH=src python3 -m replica demo

# 2. 一行命令用你自己的历史笔记/邮件/周报建好完整 .replica/ 个人副本目录
PYTHONPATH=src python3 -m replica quickstart ./my-notes --out .replica
```

---

## 10 秒对比：同样是「周四约改期 + 同步项目进展」

| 方案 | 实际输出效果 | 核心差距 |
|---|---|---|
| **裸大模型直出** | *“您好！值得注意的是，我们持续赋能构建闭环……明天全天期待沟通，顺颂商祺！”* | 堆满 AI 套话、不知道对方和你很熟、也不知道你上午有会。 |
| **普通去 AI 味 Skill** | *“我最近在优化构建脚本，如果明天方便可以聊聊。”* | 口吻干净了，但忘掉你的 `40m -> 6m` 真实指标，也忘了你的日历冲突，每次都得手动重贴背景。 |
| **Replica 个人副本** | *“Alex，明早 10 点有冲突，15:00 后我有整块空闲。构建管线加完清单校验后冷构建排查从 40m 降到 6m，你看 15:30 过一下细节？”* | 先由 `pack` 读出对象关系、项目指标、`.ics` 空档并剥离私密段落，起草后再过 `lint --privacy` 与 `verify-edit` 硬门禁。 |

---

## 四大日常场景 + 自动改稿学习

| 场景 | 在对话框说一句 | 对应的一行 CLI（可复现） |
|---|---|---|
| **微信 / 短信 (`sms`)** | `用我的口吻回条短消息给 Alex，只要两句话` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene sms --to Alex` |
| **工作邮件 (`email`)** | `结合项目记录写一封结论先行的同步邮件` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene email --topic Cache` |
| **发言稿 / 分享 (`speech`)** | `按我平时节奏整理一份技术分享口播提纲` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene speech --topic CLI` |
| **日历冲突与约时 (`calendar`)** | `读 calendar.ics 避开专注时段找空闲时间` | `PYTHONPATH=src python3 -m replica pack examples/demo_replica --scene calendar --ics examples/demo_calendar.ics` |
| **改稿反哺规则 (`learn`)** | `从我这几周改过的文档抽取出禁用词补丁` | `PYTHONPATH=src python3 -m replica learn --from-pairs examples/demo_pairs` |

检查任何草稿只需一条命令（如果同目录存在 `privacy.toml` 会自动生效；对 Agent 可直接走 `stdin` 或 `--text`，自动向上发现 `.replica/`，零临时文件）：

```bash
# Agent / 终端免写临时文件，一次完成 去AI味 + 隐私门禁 + 数字守恒校验
printf "明早 10 点有冲突，下午 15:00 后有空。" | PYTHONPATH=src python3 -m replica check --scene sms --strict --json --stdin

# 或者配合 --config 校验磁盘上的草稿文件
PYTHONPATH=src python3 -m replica lint draft.txt --config examples/demo_replica/replica.toml --register sms --plain-text --strict
```

运行真实语料误报与召回基准测试（已固化 `9` 篇 2022 年前开源中文工程原文 + `15` 篇分场景基线，结构性误报率 `0.0%`、负样本召回率 `100.0%`）：

```bash
# 运行完整基准套件（自动校验所有文件 SHA-256）
PYTHONPATH=src python3 -m replica eval

# 用你自己的个人写作目录实测误报率
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

---

## 为什么做成四层可执行的 `.replica/` 架构

市面上的方法分别停在半路：**个人克隆工具**没有发送前隐私门禁和去 AI 味检查，**纯人设文件夹**没有按场景切片导致上下文膨胀，**纯去 AI 味工具**则是无状态的“一次性过滤器”。Replica 将四件事合成零外部依赖的确定性管线：

```mermaid
flowchart TD
    A["历史文本 + 编辑记录"] --> B["Layer 1: 个人内核 (.replica/)<br/>quickstart / init --bundle"]
    B --> C["Layer 2: 场景与受众编译器 (replica pack)<br/>自动剥离 private 段 + 匹配对象/项目/.ics 空档"]
    C --> D["宿主 Agent 起草<br/>仅加载 nofluff 原则与场景匹配正例"]
    D --> E["Layer 3: 零模型发送门禁<br/>replica lint (--config + privacy.toml) & verify-edit"]
    E -- "命中隐私泄密 / AI 味 / 丢数字" --> D
    E -- "放行" --> F["发送成稿"]
    F --> G["Layer 4: 零摩擦差分解构 (replica learn)<br/>从文件夹 pairs / git diff / ledger 反哺规则"]
```

`.replica/` 个人副本目录全部由可读可 Git 管理的 Markdown 与 TOML 组成：

```text
.replica/
├── identity.md        # 身份锚点（用 <!-- visibility: public|work|private --> 严格隔离）
├── voice-card.md      # 计量基线 + 去重挑选的 3-5 段原声正例
├── replica.toml       # 分语域标点阈值（general/notes/email/sms/speech）与自学习禁用词
├── lexicon.json       # 从个人语料编译的零命中 AI 行话索引（仅存词频计数，零原文）
├── critiques.jsonl    # 主观品味判例账本（substance/structure/voice，驱动独立冷审稿）
├── privacy.toml       # 发送前硬拦截词表与正则（命中即 exit 1 并自动打码日志）
└── memory/
    ├── projects.md    # 问题 -> 机制 -> 已核验指标（支持 topic 关键词精准切片）
    ├── people.md      # 对象关系、称呼习惯与沟通禁忌
    └── prefs.toml     # 工作时段、会议缓冲（buffer_minutes）与专注保护时段
```

---

## 边界声明（Non-Goals）与隐私保证

- **不绕过 AI 检测器**：不做概率对抗或同义词洗稿，所有门禁围绕**事实与数字守恒、结构清晰、语域不串台、个人隐私不外泄**建立。
- **不把日记混入正式邮件**：`pack` 默认剥离所有 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块，`init` 在发现 `80%` 以上语料为随笔时自动发出语域偏斜告警。
- **本地仓库零个人真实数据**：`.gitignore` 默认屏蔽 `raw-corpus/`、`private/`、`.replica/` 与 `*.jsonl`，仓库内 `examples/` 下的语料、日历与身份包均为合成演示数据。

---

## 调研底稿与技术文档索引

| 文档 | 内容说明 |
|---|---|
| [`docs/product-thesis.md`](docs/product-thesis.md) | **产品总纲与双支柱定位**：去 AI 化（De-AI / Anti-Slop）× 个人拟真与蒸馏（Personal Fidelity & Distillation） |
| [`docs/de-ai-mask-methodology.md`](docs/de-ai-mask-methodology.md) | **从 0 构建个人语言规范性 Mask 方法论**：三条去 AI 味金方法、语域去混杂教训与双脑 Personal Critic（`lexicon.json` + `critiques.jsonl`） |
| [`benchmarks/README.md`](benchmarks/README.md) | 2022 年前真实中文开源语料与多场景写入基准（`49` 份 SHA-256 锁定样本与 `replica eval`） |
| [`docs/research/second-identity-instantiation.md`](docs/research/second-identity-instantiation.md) | 4 层可执行个人副本架构规格与市场主流方案对抗对照 |
| [`ROADMAP.md`](ROADMAP.md) | 项目定位、五项原创机制及 M0–M4 演进里程碑 |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | 兼容 Claude Code / Codex / Cursor / DSH 的标准 Agent Skill 定义 |
| [`docs/research/architecture.md`](docs/research/architecture.md) | Stage-1 正向语声规范、Stage-2 门禁体系与条件微调升级阈值 |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | `13` 个去 AI 味开源项目代码拆解、机制 `E01–E11` 与反例记录 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | `6` 个写作/人设蒸馏仓库的代码与 Issue 级审计 |
| [`docs/chinese-deai-and-nofluff.md`](docs/chinese-deai-and-nofluff.md) | 中文去 AI 味实战基准与标点量化标定 |
| [`docs/research/literature-and-google.md`](docs/research/literature-and-google.md) | 2023–2026 学术蒸馏与风格迁移论文一手摘录 |

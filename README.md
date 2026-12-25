<p align="center">
  <img src="docs/assets/banner.svg" alt="Replica — Personal Voice & Identity Replica + Deterministic Outbound Gate" width="100%"/>
</p>

<p align="center">
  <b>简体中文</b> · <a href="README.en.md">English</a> &nbsp;|&nbsp;
  <a href="https://github.com/iridyne/replica/actions/workflows/ci.yml"><img src="https://github.com/iridyne/replica/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-%3E%3D3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Dependencies-Stdlib%20Only-2ea44f?style=flat-square" alt="Zero Dependencies"/></a>
  <a href="skills/replica/SKILL.md"><img src="https://img.shields.io/badge/AgentSkills-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-6f42c1?style=flat-square" alt="AgentSkills"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="MIT"/></a>
</p>

**Replica 用你自己的旧邮件、笔记和聊天记录编译出一份「个人语气与身份数字副本」，让编码 Agent 按你的口吻、立场与场景边界替你起草——同时用零配置确定性校验守住隐私隔离，拦住改稿丢数字、编链接和未填占位符。**

<p align="center">
  <img src="docs/assets/promo-zh.gif" alt="Replica 演示：个人语气校准与确定性事实门禁" width="100%"/>
</p>

> 纯 Python 3.12+ 标准库零依赖，本地运行，`<50ms` 完成检查。
> **CI 基准**：`0/24` 人类原文结构误报（含 9 篇 2022 年前中文开源文档） · `25/25` 已知套话与泄密样例召回 · `6/6` 改稿数字/链接守恒。

---

## 它分两层干活

1. **个人语气与身份副本（从你的真实语料编译，按场合隔离）**
   扫描你的 `.md`、`.txt`、`.eml`/`.mbox`、Flomo/Notion `.html` 或聊天导出，提炼属于你的句式节奏、常用写法、词汇偏好与历史改稿边界，并按输入介质与外发场景物理隔离（避免私密随笔串台进正式邮件）。**没有匹配当前场景的个人配置时，默认不会强套标点密度上限**。
2. **隐私与事实硬底线（零配置，每次改稿自动把关）**
   对照原稿检查丢数字、改链接、编引用；拦住未填占位符（`[TODO]`）、残留的助手寒暄和内部引用标记；配置 `privacy.toml` 后，隐私词命中直接阻断。

---

## 30 秒安装

```text
# 直接贴进 Claude Code / Codex / Cursor 对话框
帮我安装这个 skill：https://github.com/iridyne/replica
```

```bash
# 或一行命令装入支持 AgentSkills 的工具
npx skills add https://github.com/iridyne/replica
```

```text
# 或作为 Claude Code 原生插件安装（Skill + PostToolUse Hook；工作区有 .replica/ 时自动启用）
/plugin marketplace add iridyne/replica
/plugin install replica@replica
```

### 先试零配置检查（不用准备语料）

```bash
# 改稿前后核对：丢数字、改链接、残留占位符与明确语病
PYTHONPATH=src python3 -m replica check --review --before original.md revised.md

# 局部检查一段草稿（有原稿对比时，数字或受保护内容变动会直接提示）
PYTHONPATH=src python3 -m replica check --review --text '故障不是磁盘满了，而是权限不足。'
```

`--review` 只拦隐私、明确缺陷、已知病句和改稿丢事实；风格建议留给当前会话结合上下文判断，不会因为一句正常对比或个人偏好强行打回。只有你想让**任何**建议都返回非零退出码时，才加 `--strict`。

### 再喂自己的语料（可选）

装进 Agent 后直接用自然语言说就行：

| 你对 Agent 说 | 后台执行什么 |
|---|---|
| `用 replica 扫描 ./my-notes 建好 .replica 风格库` | `quickstart` 编译你的句长节奏、段落结构、零命中词表（`lexicon.json`），并切出 **20% 封存集** |
| `用我的口吻给 Alex 回条消息：下午 15:00 后有空` | `pack --scene sms` 剥离私密段落 → 起草 → `check --stdin --review --json` |
| `从本机 Claude Code / Codex 会话里整理我打回过的表达` | `learn --from-sessions` 从 JSONL 日志提取真实纠偏，生成规则补丁 |
| `这封手改后的邮件才像我，学进 .replica` | `ingest --scene outreach --stdin` 过隐私与质量检查后加入正例库 |
| `检查这版简历改稿有没有丢指标或变夸大` | `normative diff` 对照原稿审计漏数字、漏技术词、删限定语或新增机翻词 |
| `用 replica status 看看对我学了多少` | 5 维就绪检查与分场景状态，标出还缺什么样本 |

需要精确只改某几行时，可以用 `--edits plan.json` 在本机离线应用局部修改，不覆盖原稿，遇到风险行自动保留原文：

```json
{"edits":[{"line":1,"old":"先说明一下，","new":"","reason":"后文已说明测试范围"}]}
```

```bash
PYTHONPATH=src python3 -m replica check --text '先说明一下，线上还没测。' --edits plan.json --json
```

---

## 明确不做什么（Non-goals）

- **不承诺通用「去 AI 味」**：什么是「AI 味」高度主观，而且会随每个人接触 AI 的程度不断漂移——就像人群里找伪人，越怀疑越容易把自己本来的表达也划成异己。Replica 帮你对齐**自己的标准**，不替所有人裁判。
- **不做 AI 检测器对抗或同义词洗稿**：不研究绕过概率检测器。
- **不替你保证语义真假或读者满意度**：确定性规则只能管事实守恒、隐私和词法/句法；在[一次作者盲测](docs/research/normative-phase3-human-eval.md)里，它只猜对了 10 次偏好中的 6 次。风格提示永远只是参考，定稿还是你拍板。
- **不把私密内容混进外发稿**：`pack` 默认剥离 `<!-- visibility: private -->` 与 `<!-- private:start -->...<!-- private:end -->` 块；`privacy.toml` 命中直接阻断并打码日志。

---

## 公开基准（`replica eval`）

[`benchmarks/`](benchmarks/README.md) 包含 55 份带校验和的固定样本：9 篇 2022 年前 MIT/Apache 中文开源原文（Vue / Ant Design / TiDB / OceanBase / frp / JavaGuide / Arthas / Rust Book / Hexo）+ 15 篇分场景基线 + 25 篇套话/泄密样例 + 6 组改稿对照。

```bash
PYTHONPATH=src python3 -m replica eval
PYTHONPATH=src python3 -m replica eval --corpus ./my-notes --register email --config .replica/replica.toml --plain-text
```

- 人类原文结构性误报：`0/24`（`0.0%`，CI 门槛 `<= 5.0%`）
- 套话、语病与泄密召回：`25/25`（`100.0%`）
- 改稿数字与链接守恒：`6/6`（`100.0%`）

---

## 独立 BYOK 命令行（没有 Coding Agent 时）

```bash
git clone https://github.com/iridyne/replica.git && cd replica

# 10 秒离线演示（不需要 Key）
PYTHONPATH=src python3 -m replica demo

# 接自己的 Key（OpenAI / DeepSeek / OpenRouter / Anthropic / 本地 Ollama）
export DEEPSEEK_API_KEY="sk-..."
PYTHONPATH=src python3 -m replica draft --scene email --to Alex --topic Cache "明天 15:00 后有空，冷构建从 40 分钟降到 6 分钟"
PYTHONPATH=src python3 -m replica rewrite --scene email ai_draft.txt
PYTHONPATH=src python3 -m replica rewrite article.md --scene general --minimal --json --out revised.md
```

本地 `.replica/llm.toml` 只保存 `api_key_env` 变量名，拒绝明文 `api_key`；Ollama（`http://localhost:11434/v1`）免 Key。

---

## 验证改稿与进阶文档

想用盲测或配对脚本自己验证规则有没有帮倒忙，参见 `examples/arena_tasks.json` 与 `benchmarks/paired_rules.py`（[270 篇实验与复算方法](docs/research/writing-utility.md)）。更深入的设计细节与踩坑记录都在 `docs/`：

| 文档 | 内容 |
|---|---|
| [`docs/dogfooding-log.md`](docs/dogfooding-log.md) | 真实自用翻车与演进记录（含未解决边界） |
| [`docs/architecture-formal.md`](docs/architecture-formal.md) | 四阶段架构设计、语域矩阵与启发式说明 |
| [`docs/research/normative-phase3-human-eval.md`](docs/research/normative-phase3-human-eval.md) | 真人 10+10 盲测与 Layer-0（80% ASD-STE100 + 反机翻）报告 |
| [`docs/research/writing-utility.md`](docs/research/writing-utility.md) | 270 篇改稿实验、失误分析与复算方法 |
| [`docs/research/anti-slop-benchmark.md`](docs/research/anti-slop-benchmark.md) | 13 个同类开源项目代码拆解与反例 |
| [`docs/research/voice-distillation-methods.md`](docs/research/voice-distillation-methods.md) | 6 个声音/人设蒸馏仓库代码与 Issue 审计 |
| [`skills/replica/SKILL.md`](skills/replica/SKILL.md) | Agent Skill 规范与 Claude Code `PostToolUse` Hook 说明 |
| [`ROADMAP.md`](ROADMAP.md) | 当前短板与后续计划 |

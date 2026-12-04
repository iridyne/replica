# Replica 产品基调与双支柱设计哲学（De-AI × Personal Distillation）

> **核心定位（Product Thesis）**：Replica 不是单一的「去 AI 味提示词」，也不是孤立的「数字分身人格模板」，而是把**去 AI 化（De-AI / Anti-Slop，减法净化与确定性门禁）**与**个人拟真与蒸馏（Personal Fidelity & Distillation，加法记忆与语声建模）**融合为一体的可执行个人副本（Executable Personal Replica）产品。

---

## 一、为什么把「去 AI 化」和「个人拟真」融成同一个产品

市面上围绕 LLM 个人写作与表达的开源方案长期割裂在两个孤岛里，各自只解决了半个问题：

| 独立流派 | 代表思路与擅长面 | 单独使用的结构性缺陷 |
|---|---|---|
| **纯去 AI 化（De-AI / Anti-Slop / Desloppify）** | 删空话套话、去翻译腔、做句长打磨与违禁词检查 | **无状态、无身份**：文字被“洗干净”了，却彻底丢掉了你是谁、收件人和你熟不熟、你手里握着哪组真实项目指标，以及你周四下午几点有空。每次发消息前仍需人手重写一遍背景。 |
| **纯个人拟真 / 蒸馏（Persona Distillation / `SOUL.md`）** | 抽历史聊天/笔记提炼思维方式、人设卡或本地微调 | **缺乏外发护栏与去污染机制**：一旦直接让模型按长期笔记角色扮演，极易把私密随笔的口癖混进对外正式邮件，在改稿时顺手丢掉关键数值或链接，甚至陷入“不是……而是……”式的戏剧化 AI 腔调。 |

Replica 的产品基调很明确：**只做“像你本人”但不做卫生拦截，产出的文本依然充斥 AI 腔和泄露风险；只做“去 AI 化”却没有个人身份、项目与日程记忆，产出的永远是匿名合格但冰冷陌生的流水线文本。** 两条能力只有在同一个运行管线里协同，才能交付真正能直接发出去的作品。

---

## 二、加法蒸馏 × 减法门禁：双支柱在 4 层架构中的分工

为了避免「在生成提示词里塞满长禁词表导致模型注意力污染」，Replica 采用**前加后减、生成与检验解耦**的架构映射两根产品支柱：

```mermaid
flowchart LR
    subgraph P1["支柱 A · 个人拟真与蒸馏（加法：记住你是谁）"]
        L1["Layer 1: .replica/ 内核<br/>identity · voice-card · memory"]
        L2["Layer 2: 场景编译器 replica pack<br/>按 sms/email/speech/calendar 切片并剥离 private"]
        L4["Layer 4: 差分解构 replica learn<br/>从 pairs / git diff 回收本人真实删改习惯"]
    end

    subgraph P2["支柱 B · 去 AI 化与确定性护栏（减法：拦住模型通病与越界）"]
        L3A["Layer 3: replica lint (--privacy)<br/>语域标点基线 · 中文二阶 AI 味 · 隐私硬拦截"]
        L3B["Layer 3: verify-edit<br/>数字 / 版本 / URL 100% 守恒与防反讽回退"]
        M2["M2 Eval: replica eval<br/>2022 年前真实人类开源语料 <5% 误报基准"]
    end

    L1 --> L2 --> D["宿主 Agent 起草<br/>(只见纯净正例与对口背景)"] --> L3A --> L3B --> OUT["可直接外发的个人成稿"]
    OUT -. "人工微调后沉淀" .-> L4 -. "更新 replica.toml / voice-card" .-> L1
    M2 -. "卡住新规则合并阈值" .-> L3A
```

1. **支柱 A：个人拟真与蒸馏（Personal Fidelity & Distillation）**
   - **语声与停顿指纹**：从作者历史真实文本提取分句长度中位数、句长突发度与中英混排习惯（[`stylometry.py`](../src/replica/stylometry.py)），再由 MMR 算法剔除父子片段重合后选出高代表性原声正例（[`compiler.py`](../src/replica/compiler.py)）。
   - **场景与关系切片**：拒绝把几万字完整笔记直接塞给模型；写之前先跑 `replica pack`，只抽出当前场景（微信短回复 / 工作邮件 / 口播演讲 / `.ics` 日历约时）需要的对象关系、经过验证的项目事实与可用空档（[`packer.py`](../src/replica/packer.py)）。
   - **低摩擦持续对齐**：通过 `replica learn` 从用户平时真实的 `draft -> final` 文件夹或 `git log` 变更里抽取高频删掉的表达与标点节奏变化，让副本越用越像本人，而不是越用越飘（[`learner.py`](../src/replica/learner.py)）。

2. **支柱 B：去 AI 化与确定性安全门禁（De-AI / Anti-Slop & Guardrails）**
   - **零模型调用确定性检查**：在文本离开工作区前跑 `replica lint`，硬拦截未填占位符、Chatbot 客套套话、纯文本邮件里的 Markdown 符号残留以及隐私红线命中（`privacy.toml` 触发即退出 `1` 并对日志自动打码），并对可关闭的 `Track B` 给出精确到行与片段的中文二阶 AI 味提示（[`linter.py`](../src/replica/linter.py)）。
   - **事实与数值守恒护栏**：用 `verify-edit` 逐项比对改写前后的数字、单位、链接与代码标识，拒绝模型在润色过程中偷偷“四舍五入”、丢参数或编造来源。
   - **预大模型真实语料误报底线**：通过 `replica eval` 锁定 `2021-12-31` 前的开源中文工程原文（[`benchmarks/README.md`](../benchmarks/README.md)），确保所有默认结构化去 AI 味规则在真实人类文本上的误报率不超过 `5%`。

---

## 三、产品演进不变式（Product Invariants）

无论后续演进到哪一阶段，Replica 始终坚守四条产品底线：

1. **纯本地可审计纯文本内核**：核心状态永远保存在 `.replica/` 下的 Markdown 与 TOML 中，可用 Git 审阅、回滚与权限分级，不把个人长期记忆锁死在黑盒向量库或私有云里。
2. **零外部运行时依赖**：仅靠 Python `3.12+` 标准库运行所有统计、`.ics` 解析、规则检查与评测基准，确保任意终端、脚本或编码 Agent（Claude Code、Codex、Cursor、DeepSeek Harness 等）一键可用。
3. **诚实边界，绝不做概率洗稿器**：不去对抗或规避概率型 AI 检测器，所有“去 AI 化”均落回语言清晰度、事实守恒、分场景克制与个人风格一致性。
4. **私有层物理隔离**：所有 `<!-- visibility: private -->` 段落与本地禁词表默认止步于 `pack` 与 `lint --privacy` 边界之外，确保开源仓库零个人信息、用户真实副本零跨界泄露。

# Replica Target & Roadmap

> 从一次个人写作实战沉淀出来的开源个人声音复刻与去 AI 味新范式标准。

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

## 四、分阶段演进路线图（M0 至 M4）

### M0：方法论确立与单机原型验证（已完成）

- 交付一手调研基线，涵盖 19 个外部工具与多篇 2023 至 2026 年风格迁移研究。
- 落地零依赖核心模块 `stylometry`、`linter`、`observer` 与 `cli`，提供 `profile`、`lint`、`verify-edit`、`observe` 与一键 `demo` 命令。
- 完成中文语域预设与误报标定，10 项单元测试及严格邮件检验全部通过，详见 [`docs/research/architecture.md`](docs/research/architecture.md) 与 [`examples/voice-card.example.md`](examples/voice-card.example.md)。

### M1：面向新用户的 10 分钟开箱体系与四层个人副本（`v0.2.0` 已落地核心组件，待跨作者盲测校准）

- 已实现 `replica quickstart` 与 `replica init --bundle`（[`src/replica/compiler.py`](src/replica/compiler.py)）：除生成 `voice-card.md` 与 `replica.toml` 外，可幂等搭建 `.replica/` 四层包（`identity.md`、`privacy.toml`、`memory/{projects.md,people.md,prefs.toml}`），并消除正例挑选中的父子片段重合与同源扎堆。
- 已落地 Layer-2 场景与受众编译器 `replica pack`（[`src/replica/packer.py`](src/replica/packer.py)）：支持 `sms`、`email`、`speech`、`calendar` 四场景最小切片，自动剥离 `<!-- visibility: private -->` 与私密块，并内置零依赖 RFC-5545 `.ics` 解析与冲突/缓冲空档计算。
- 已落地 Layer-3 发送前隐私与分语域门禁（[`src/replica/linter.py`](src/replica/linter.py)）：新增 `sms`（拦截 `您好/盼复/顺颂商祺` 客套头）与 `speech`（拦截超长气口从句）预设，并支持加载 `privacy.toml` 对外发敏感词/正则执行脱敏硬拦截（不可被 `disabled_rules` 关闭）。
- 已落地 Layer-4 零摩擦改稿学习器 `replica learn`（[`src/replica/learner.py`](src/replica/learner.py)）：直接扫描成对 `draft/final` 目录、本地 `git log` 变更或 `observe` JSONL 台账，提取高频删改词与停顿节奏偏移，输出待人审的 `replica.toml` 补丁。
- 已更新一句话触发式 [`skills/replica/SKILL.md`](skills/replica/SKILL.md) 与合成四场景演示套件（`examples/demo_replica/`、`examples/demo_calendar.ics`、`examples/demo_pairs/`），后续进入 M2–M4 多作者盲测与误报率统计基准建设。

### M2：跨语域校准基准与误报治理（真实语料评测闭环已落地）

- 已上线 `replica eval` 基准测试模块与 CLI（[`src/replica/evaluator.py`](src/replica/evaluator.py)、[`benchmarks/README.md`](benchmarks/README.md)）：汇总 `9` 篇 2022 年前开源中文文档（MIT / Apache-2.0，固定 commit SHA 与 SHA-256）、`15` 篇分场景样本、`16` 条负样本及 `6` 组 `verify-edit` 对照；实测捕获并修正 `zh-long-pre-modifier` 与 `zh-unprompted-negation` 真实误报，将结构性误报率由 `20.8%` 压至 `0.0%`（召回率 `100.0%`）。
- 确立并写死误报门禁：新增中文规则如果在人类正样本集上误报率超过 `5%`（`--max-fp-rate 0.05`），直接拒绝合入默认配置；同时支持 `--corpus <dir>` 在本地直接用真实写作历史复核误报率。
- 仍留待后续完善：持续扩充多位不同人类作者的无 AI 辅助长短文，并将 `learn` 提取的高频改动习惯进一步自动化闭环进个人 `voice-card` 迭代。

### M3：盲测评估协议与事实守恒验证

- 落地匿名化盲测配对工具：针对同一批封存提示词，匿名打乱原始输出、通用润色稿与 Replica 成稿，供作者或第三方盲选并统计胜率。
- 在现有数字与链接对比之外，增强 `verify-edit` 对专有名词、版本约束与限定词强度的自动化核对，杜绝降调改写导致的语气失真。
- 建立公开失败账本，实名记录各类试错后被推翻的规则或提示词设计，避免后续重复踩坑。

### M4：对外开源发布与可选 Stage 3 数据导出

- 在至少 3 位不同写作者、2 种以上公开文体上验证盲测正收益并消除作者绑定痕迹后，评估将 `replica` 作为公开标准项目开放。
- 面向在单语域积累 50 篇以上高质量 `original -> final` 改稿对的用户，提供标准 JSONL 偏好数据导出器，对接外部微调或对齐训练，同时保持核心包体持续零依赖。

---

## 五、成功判据（Definition of Success）

只有同时满足下面四条硬标准，Replica 才算真正从个人笔记升级为可推广的通用标准：

1. **上手速度**：新用户准备好本地过往文稿，10 分钟内无需额外安装包就能生成个人声纹档案与首张 `voice-card` 并跑通 `lint`。
2. **事实安全**：经过任何 Stage 2 改稿建议处理后的文本，关键数值与来源链接保留率达到 `100%`。
3. **低误报率**：在标准人类工程短文与书面长文中，严格模式误报率低于 `5%`，不逼着作者改成无菌的流水线句子。
4. **盲测有效**：在封存测试集上，经过 Replica 产出的稿件在匿名评审中的「最像原作者且无 AI 感」得票率稳定高于裸模型直出及常规通用润色模板。

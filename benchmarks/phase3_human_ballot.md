# Replica v0.5 Phase 3 — 10-Pair Human Boundary Ballot (< 2 min)

> 每题两段文本描述**同一件事**，均已剔除明显低级 AI 废话，只保留真实表达取舍。
> 凭直觉选你更认可的一版即可：`T01: 1`, `T02: 2 (理由可选，5字以内)` —— 共 10 题。

## T01 (`resume` · `ZH`)

**[1]**
针对多套工程表工具重复开发检索与模型调用的问题，抽象统一处理流程并沉淀为生产 Python 框架，将前置规则、向量检索、工具调用及 429 限流熔断收口至框架层。
重构台架信号映射应用，常规项走规则索引、疑难项由工具调用 Agent 查库并对照通道图拦截编造节点，故障恢复率由 *89%–98% 提升至 94%–100%*。

**[2]**
针对多套工程表工具重复开发检索与模型调用的问题，提炼统一处理流程并抽离为生产 Python 框架，将前置规则、向量检索、工具调用及 429 限流熔断收进框架层。
重构台架信号映射应用，常规项走规则索引、疑难项由工具调用 Agent 查库并对照通道图拦截编造节点，故障恢复率由 *89%–98% 提至 94%–100%*。

---

## T02 (`resume` · `ZH`)

**[1]**
双通道交互与边界假说：复盘 1,104 场真实对话数据并在盲测中发现，用户中途打断有 *60%* 只是补充新信息而非报错，且长任务百倍信息压缩易掩盖偷换前提；据此提出将打断拆为“中途补信息 / 回滚纠错”双通道，并在长任务启动前锁定数据源与假设边界。
规则试用淘汰与防伪统计：实测全局 MCP 会让首轮上下文膨胀 61.8%，只看修改前后对比会因任务连续产生 *41.6%* 假阳性；据此提出为新规则设置 20 次会话试用期与随机交替配对置换检验（将假阳性压至 5.6%），精简工具与行校验编辑落地后，编辑报错由 *7.21% 降至 0.81%*。

**[2]**
双通道交互与前置边界：复盘 1,104 场真实对话数据并在盲测中发现，*60%* 的用户中途打断为补充新信息而非报错，长任务百倍信息压缩易掩盖偷换前提；将单一打断拆分为“中途补信息 / 回滚纠错”双通道，并在长任务启动前锁定数据源与假设边界。
规则试用淘汰与防伪统计：实测全局 MCP 使首轮上下文膨胀 61.8%，仅看修改前后对比会因任务连续产生 *41.6%* 假阳性；设置新规则 20 次会话试用期与随机交替配对置换检验（将假阳性压至 5.6%），精简工具与行校验编辑落地后，编辑报错由 *7.21% 降至 0.81%*。

---

## T03 (`resume` · `ZH`)

**[1]**
容器持续集成系统（GitHub *440 stars*）：调研同类开源实现并确定工作流选型，实现 YAML 解析器与 Docker 容器运行时集成。
容器调度器改造：在保留原树形资源结构的前提下，为开源调度框架引入类 Kubernetes 调度模型。

**[2]**
开发基于 Docker 的持续集成与部署系统，在 GitHub 获得 *440 stars*；调研同类开源实现后确定工作流选型，实现 YAML 解析器与容器运行时集成。
改进开源容器调度框架的调度器，在保留原有树形资源结构的前提下引入类 Kubernetes 调度模型。

---

## T04 (`resume` · `ZH`)

**[1]**
定位并解决无界查询叠加内存碎片引发的主机 OOM，收紧 cgroup 内存限额并补齐水位保护。
排查出健康检查正常但后台队列已静默落后的隐蔽故障，将存活探针改为真实消费进度校验，线上未再出现漏报。

**[2]**
定位并解决无界查询叠加内存碎片引发的主机 OOM 故障，通过收紧 cgroup 内存限额并补齐水位保护提升稳定性。
排查出健康检查正常但后台队列已静默落后的隐蔽故障，将存活探针改为真实消费进度校验，实现线上零漏报。

---

## T05 (`resume` · `EN`)

**[1]**
GraphCompute: Open source software library for numerical computation using data flow graphs, primarily used for training deep learning models. Worked on APIs and performance for training models on custom accelerator units.
StreamBeam: Unified model for defining both batch and streaming data-parallel processing pipelines, along with language-specific SDKs for constructing pipelines and runners.

**[2]**
GraphCompute: Developed APIs and performance optimizations for training deep learning models on custom accelerators using data flow graphs.
StreamBeam: Built unified batch and streaming data-parallel processing pipelines with language-specific SDKs and runners.

---

## T06 (`resume` · `EN`)

**[1]**
Designed and provisioned AWS cloud infrastructure to meet security compliance and acquire a regional financial services license, saving over *30%* of overall AWS costs via a quarterly Reserved Instance and Savings Plan purchasing strategy and Graviton migration, while rolling out Okta SSO across 20 internal systems under a Hub-and-Spoke account structure.

**[2]**
Designed and provisioned the cloud infrastructure on AWS to meet security compliance and acquire a regional financial services license.
Saved over *30%* of overall AWS costs by setting a quarterly purchasing strategy for Reserved Instances and Savings Plans and migrating workloads to Graviton instances.
Introduced Okta employee identity management, configuring SSO across 20 internal systems under a Hub-and-Spoke account structure.

---

## T07 (`readme` · `ZH`)

**[1]**
本工具从本地旧邮件与笔记中按载体可信度提取句长节奏、句式与词频特征，并在 Agent 写稿后自动检查套话、敏感词和数字链接是否遗漏，全程只用 Python 标准库离线运行。

**[2]**
本工具从本地旧邮件与笔记中按载体可信度提取节奏、句式与词频特征，并用写后钩子离线拦截套话、敏感词和数字链接遗漏。
明确边界：规则只能做零误伤护栏，判断不了论点本身对不对，也识别不出不带套话的细微语境官腔。

---

## T08 (`readme` · `EN`)

**[1]**
Pipeline: `Ingest -> Quote-Strip -> PostToolUse Gate` (<50ms offline execution on Python 3.12+ standard library, zero third-party dependencies, verified across 44 unit tests).

**[2]**
Checks outgoing drafts in <50ms with Python's standard library, catching known clichés, privacy leaks, and dropped numbers or URLs.
Limitations: deterministic checks cannot evaluate technical correctness or subtle phrasing nuance without a source diff.

---

## T09 (`outreach` · `ZH`)

**[1]**
你好，在社区看到你们招远程全栈工程师，发封邮件自荐。
我日常主要用 TypeScript、React 和 Python，目前在车企负责内部多智能体工具与数据应用开发，之前也参与过几个开源项目的维护，熟悉前后端独立交付。
如果背景合适，希望能有机会和团队进一步沟通。

**[2]**
你好，看到你们在招远程全栈工程师，我正好自荐下：
主力写 TypeScript / React 和 Python，目前在车企做多智能体工具链，最近也在开源仓库合入过终端内存泄漏修复（#8279）和异步评测修复（#3801），主页 https://github.com/example/dev。
请问团队目前主要做什么产品方向？另外这个岗位的月薪预算和结算方式是怎么安排的？

---

## T10 (`outreach` · `EN`)

**[1]**
Hi Alex, saw your post for the backend role. I mostly write Go and TypeScript (UTC+8).
I read through the runner code and opened PR #412 fixing the retry timeout bug where dropped sockets hung worker shutdown.
What timezone overlap are you targeting for this role?

**[2]**
Hi Alex, I came across your backend engineering opening and wanted to introduce myself.
Over the past few years I have built distributed Go and TypeScript services, focusing on worker reliability, queue consumers, and clean test coverage in remote teams.
I would love to share my resume and chat whenever convenient for you.

---

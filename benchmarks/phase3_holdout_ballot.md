# Replica v0.5 Phase 3 — 10-Pair Human Boundary Ballot (< 2 min)

> 每题两段文本描述**同一件事**，均已剔除明显低级 AI 废话，只保留真实表达取舍。
> 凭直觉选你更认可的一版即可：`S01: 1`, `S02: 2 (理由可选，5字以内)` —— 共 10 题。

## S01 (`resume` · `ZH`)

**[1]**
梳理 14 张核心报表 SQL 的分区裁剪条件，补齐缺失的排序键前缀，高峰期 P95 查询耗时从 8.4 秒降到 *1.3 秒*。
排查出 ClickHouse 物化视图高频小批次写入导致合并积压的问题，改为客户端 5 秒窗口批量写入后，磁盘 IO 利用率下降 *45%*。

**[2]**
治理 14 张核心报表 SQL 分区裁剪策略并沉淀排序键规范，高峰期 P95 查询耗时从 8.4 秒降至 *1.3 秒*。
排查 ClickHouse 物化视图高频写入积压问题，将小批次写入收口至客户端 5 秒窗口缓冲层，磁盘 IO 利用率下降 *45%*。

---

## S02 (`resume` · `ZH`)

**[1]**
基于 FreeRTOS 编写工业温控器 Modbus RTU 通信栈与看门狗恢复逻辑，在严苛的 72 小时高温老化箱测试中实现串口零死锁，彻底解决固件升级校验痛点。

**[2]**
基于 FreeRTOS 编写工业温控器的 Modbus RTU 通信栈与看门狗恢复逻辑，在 72 小时高温老化箱测试中未再出现串口死锁。
配合硬件同事用逻辑分析仪抓取 SPI 时序毛刺，调整片选延时与 DMA 缓冲区对齐，解决固件升级偶发校验失败问题。

---

## S03 (`resume` · `ZH`)

**[1]**
编写 Rust 命令行工具解析 40GB 级 Nginx 访问日志并按状态码与上游耗时聚合，相比旧版 Python 脚本执行时间从 28 分钟缩短到 *52 秒*。
在内部部署平台接入发布前 Terraform plan 变更自动回帖，须经人工确认后才放行执行，防误删生产 RDS 实例的拦截流程已试运行 3 周。

**[2]**
日志聚合工具（Rust）：解析 40GB 级 Nginx 访问日志并按状态码与上游耗时聚合，执行时间由旧版 Python 脚本的 28 分钟缩短到 *52 秒*。
生产 RDS 防误删拦截：在内部部署平台接入发布前 Terraform plan 变更自动回帖，须经人工确认后才放行执行，该拦截流程已试运行 3 周。

---

## S04 (`resume` · `EN`)

**[1]**
Rewrote the Raft log compaction path in Go to stream snapshots in 4MB chunks to successfully cut peak RSS by *48%* across 12-node clusters while implementing rigorous CI chaos tests injecting packet loss and clock skew that successfully caught two split-brain bugs before v2.4.

**[2]**
Rewrote the Raft log compaction path in Go to stream snapshots in 4MB chunks instead of buffering full state in memory, cutting peak RSS by *48%* on 12-node clusters.
Added chaos tests injecting packet loss and clock skew in CI; caught two split-brain leader election bugs before the v2.4 release.

---

## S05 (`resume` · `EN`)

**[1]**
Drafted an mTLS workload identity proposal using SPIFFE/SPIRE across 14 staging microservices to replace static API keys rotated manually every quarter.
Hardened GitHub Actions release workflows with pinned commit SHAs and OIDC short-lived AWS tokens, removing 9 long-lived IAM keys.

**[2]**
Deployed mTLS workload identity using SPIFFE/SPIRE across 14 microservices to eliminate manual quarterly API key rotation.
Hardened GitHub Actions release workflows with pinned commit SHAs and OIDC short-lived AWS tokens, removing 9 long-lived IAM keys.

---

## S06 (`resume` · `EN`)

**[1]**
BulkServe: Engineered a Hadoop-to-Cassandra bulk ingestion service with a thin REST layer for serving offline-computed data online.
Recommendations: Built offline training and online serving pipelines powering homepage and content-discovery recommendations.

**[2]**
BulkServe: Bulk data processing and ingestion service from Hadoop to Cassandra providing a thin REST layer on top for serving offline computed data online.
Recommendations: Core service for all recommendation systems on the learning platform, used on the homepage and throughout content discovery. Worked on both offline training and online serving.

---

## S07 (`readme` · `ZH`)

**[1]**
迁移链路：`Binlog 增量订阅 -> 应用层双写影子读 -> 流量切流`，可将亿级支付账单表从 MySQL 5.7 在线切至 PostgreSQL 15，实测停写窗口 `<30s`。

**[2]**
用于将亿级支付账单表从 MySQL 5.7 在线迁移到 PostgreSQL 15，利用应用层双写与后台校验和抽样把切流停写控制在 30 秒内。
局限与边界：本脚本不处理跨库存储过程改写，强一致事务路由仍需业务层配合停写窗口。

---

## S08 (`readme` · `EN`)

**[1]**
Audits revised resume bullets against their source draft to flag collapsed multi-bullet walls, dropped numbers or tool names, and deleted uncertainty qualifiers.
Limitations: this checker cannot judge prose rhythm or subtle phrasing bloat when all factual anchors remain intact.

**[2]**
Audits revised resume bullets against their source draft using deterministic lexical and structural comparisons in Python 3.12+, checking bullet counts, numbers, tool names, and qualifier changes offline.

---

## S09 (`outreach` · `ZH`)

**[1]**
你好，看到你们在招后端工程师，发信自荐。
我过去几年主要做 Go 和数据库方向，处理过高并发场景下的 Kubernetes 服务扩容负载不均与 ClickHouse 写入优化，平时习惯写清晰的排障文档与自动化回归测试。
如果团队近期还在看人，欢迎随时联系我约个时间聊聊。

**[2]**
你好，看到你们在招后端工程师，自荐一下：
平时主力写 Go 和 Python，做过 Kubernetes 下 gRPC 长连接扩容倾斜排查和 ClickHouse 批量写入优化，最近给开源驱动提过连接池泄漏修复（#1104），代码在 https://github.com/example/infra。
方便问下这个岗位目前主要负责哪块业务，以及团队的远程作息要求吗？

---

## S10 (`outreach` · `EN`)

**[1]**
Hi Sam, I saw your ML Infrastructure opening and wanted to reach out.
I have spent the past two years running LLM inference clusters on A100 GPUs, working extensively with continuous batching, latency budgets, and quantization evaluation pipelines.
I would be glad to send over my CV and schedule an introductory chat at your convenience.

**[2]**
Hi Sam, saw your post for the ML Infra role. I run vLLM continuous batching for 7B/13B models on A100s and wrote the FP8 shadow-eval harness at https://github.com/example/fp8-gate (#219).
What throughput or TTFT bottleneck is your team prioritizing right now?

---

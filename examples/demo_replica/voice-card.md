# Voice Card (Lin Chen — Synthetic Demo)

> Register: `general` | Synthetic 4-scene fixture card

## 1. Stage-1 Generative Floor (`nofluff` 2 Tests + 5 Rules)

- **Deletion Test**: Drop any adjective or transition that carries zero concrete facts.
- **Follow-up Test**: Answer what failed and how the mechanism prevents recurrence.
- **Keep register clean**: Match `sms`, `email`, `outreach`, `resume`, or `speech` constraints rather than mixing diary tone into outreach.

## 2. Selected Positive Exemplars

### E1 (`email` · `04_outreach_sample.md`)
> 周四下午那版构建脚本我们已经补了参数校验，回归耗时从 40 分钟降到 6 分钟，相关变更见 https://example.org/pr/42 ，方便的话明天 15:00 我们过一下剩余接口细节。

### E2 (`general` · `03_engineering_verdict.md`)
> 入口缺少非空校验时，空配置会静默返回 0 状态码，我们在解析层加了显式断言，连续 30 次冒烟测试再没漏放异常包。

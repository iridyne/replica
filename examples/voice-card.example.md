# Voice Card Example (Synthetic Template)

> Use this template during Stage-1 drafting. Keep lexical negative wordlists in Stage-2 `replica lint`, not inside this card.

## 1. Layer-0 Behavioral Floor (`situation -> behavior`)
- When claiming engineering impact, describe the failure boundary observed before stating the fix.
- When entering an unfamiliar domain, state the boundary plainly and show small-step verification.
- Omit generic assistant greetings, aphorism closers, and inflated significance tails.

## 2. L1 Rhythm Targets (`Floor–Target–Ceiling`)
- Comma (`，`): `20–48 / 1k`
- Period (`。`): `10–24 / 1k`
- Enumeration comma (`、`): `<= 3.0 / 1k` (max 2 items per clause)
- Semicolon (`；`), em-dash (`——`), corner brackets (`「」`): `0.0–0.5 / 1k`

## 3. Cognitive Moves (`<= 5` Delta Rules)
1. Failure mode first, guardrail second.
2. Separate framework boilerplate from measurable system edge.
3. Draw an explicit boundary between stochastic AI proposals and deterministic invariants.

## 4. Synthetic Positive Exemplars (3–5 Diverse Shots)
> 即使把调度框架搭完整了，框架本身也不能直接产生收益，真正有收益的是底层校验和容错边界。

> 我一开始并不熟悉这套硬件接口规范。后来先翻完手册，跟业务方对了一轮边界，从小样本校验做起，才把整条处理脚本稳定跑通。

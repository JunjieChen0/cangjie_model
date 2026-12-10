# 实验 1a：公开模型 × 两种评测口径（10 题）

口径见 MODELS_PLAN.md。两种口径同一评测器、同一环境，只差是否剥离 `main()`。结论限定于本次生成、该提示、该基准（每题只生成一次）。

## 1. 各模型

| 模型 | M1 正则命中 | 实际剥离 | 入口冲突 | 恢复通过 | 反向 | 原样 Pass@1 | 剥离 Pass@1 | 差值 pp | 截断/空 | 平均输出 / 思考 token |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.2-astra | 0（0.0%） | 0 | 0 | 0 | 0 | 10（100.0%） | 10（100.0%） | +0.0 | 0/0 | 94 / 0 |
| gpt-6-luna | 0（0.0%） | 0 | 0 | 0 | 0 | 8（80.0%） | 8（80.0%） | +0.0 | 0/0 | 459 / 353 |
| doubao-seed-2.1-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 7（70.0%） | 7（70.0%） | +0.0 | 0/0 | 436 / 281 |
| doubao-seed-2.1-lite | 0（0.0%） | 0 | 0 | 0 | 0 | 2（20.0%） | 2（20.0%） | +0.0 | 0/0 | 2023 / 1914 |
| deepseek-v4-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 5（50.0%） | 5（50.0%） | +0.0 | 0/0 | 947 / 809 |
| deepseek-v4-flash | 0（0.0%） | 0 | 0 | 0 | 0 | 3（30.0%） | 3（30.0%） | +0.0 | 0/0 | 345 / 247 |
| glm-5.4 | 0（0.0%） | 0 | 0 | 0 | 0 | 5（50.0%） | 5（50.0%） | +0.0 | 0/0 | 143 / 1 |
| glm-5.3-flash | 0（0.0%） | 0 | 0 | 0 | 0 | 2（20.0%） | 2（20.0%） | +0.0 | 0/0 | 113 / 3 |
| kimi-k3.1-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 8（80.0%） | 8（80.0%） | +0.0 | 0/0 | 358 / 164 |

参照与补充（不计入 F、T、τ-b）：

| 模型 | M1 正则命中 | 实际剥离 | 入口冲突 | 恢复通过 | 反向 | 原样 Pass@1 | 剥离 Pass@1 | 差值 pp | 截断/空 | 平均输出 / 思考 token |
|---|---|---|---|---|---|---|---|---|---|---|
| deepseek-v4.1-flash（教师，补充） | 0（0.0%） | 0 | 0 | 0 | 0 | 7（70.0%） | 7（70.0%） | +0.0 | 0/0 | 1290 / 1186 |

## 2. 排序

- 严格反转 F = **0/36** 对；并列变化 T = **0/36** 对
- Kendall τ-b（原样 vs 剥离，9 个模型）= **1.000**

| 模型 | 原样通过 | 原样名次 | 剥离通过 | 剥离名次 |
|---|---|---|---|---|
| gpt-6.2-astra | 10 | 1 | 10 | 1 |
| gpt-6-luna | 8 | 2 | 8 | 2 |
| kimi-k3.1-pro | 8 | 2 | 8 | 2 |
| doubao-seed-2.1-pro | 7 | 4 | 7 | 4 |
| deepseek-v4-pro | 5 | 5 | 5 | 5 |
| glm-5.4 | 5 | 5 | 5 | 5 |
| deepseek-v4-flash | 3 | 7 | 3 | 7 |
| doubao-seed-2.1-lite | 2 | 8 | 2 | 8 |
| glm-5.3-flash | 2 | 8 | 2 | 8 |

## 3. 成对差值 D（后者 − 前者，pp）

| 模型对 | 原样 D | 剥离 D | 类别 |
|---|---|---|---|
| gpt-6.2-astra vs gpt-6-luna | -20.0 | -20.0 | — |
| gpt-6.2-astra vs doubao-seed-2.1-pro | -30.0 | -30.0 | — |
| gpt-6.2-astra vs doubao-seed-2.1-lite | -80.0 | -80.0 | — |
| gpt-6.2-astra vs deepseek-v4-pro | -50.0 | -50.0 | — |
| gpt-6.2-astra vs deepseek-v4-flash | -70.0 | -70.0 | — |
| gpt-6.2-astra vs glm-5.4 | -50.0 | -50.0 | — |
| gpt-6.2-astra vs glm-5.3-flash | -80.0 | -80.0 | — |
| gpt-6.2-astra vs kimi-k3.1-pro | -20.0 | -20.0 | — |
| gpt-6-luna vs doubao-seed-2.1-pro | -10.0 | -10.0 | — |
| gpt-6-luna vs doubao-seed-2.1-lite | -60.0 | -60.0 | — |
| gpt-6-luna vs deepseek-v4-pro | -30.0 | -30.0 | — |
| gpt-6-luna vs deepseek-v4-flash | -50.0 | -50.0 | — |
| gpt-6-luna vs glm-5.4 | -30.0 | -30.0 | — |
| gpt-6-luna vs glm-5.3-flash | -60.0 | -60.0 | — |
| gpt-6-luna vs kimi-k3.1-pro | +0.0 | +0.0 | — |
| doubao-seed-2.1-pro vs doubao-seed-2.1-lite | -50.0 | -50.0 | — |
| doubao-seed-2.1-pro vs deepseek-v4-pro | -20.0 | -20.0 | — |
| doubao-seed-2.1-pro vs deepseek-v4-flash | -40.0 | -40.0 | — |
| doubao-seed-2.1-pro vs glm-5.4 | -20.0 | -20.0 | — |
| doubao-seed-2.1-pro vs glm-5.3-flash | -50.0 | -50.0 | — |
| doubao-seed-2.1-pro vs kimi-k3.1-pro | +10.0 | +10.0 | — |
| doubao-seed-2.1-lite vs deepseek-v4-pro | +30.0 | +30.0 | — |
| doubao-seed-2.1-lite vs deepseek-v4-flash | +10.0 | +10.0 | — |
| doubao-seed-2.1-lite vs glm-5.4 | +30.0 | +30.0 | — |
| doubao-seed-2.1-lite vs glm-5.3-flash | +0.0 | +0.0 | — |
| doubao-seed-2.1-lite vs kimi-k3.1-pro | +60.0 | +60.0 | — |
| deepseek-v4-pro vs deepseek-v4-flash | -20.0 | -20.0 | — |
| deepseek-v4-pro vs glm-5.4 | +0.0 | +0.0 | — |
| deepseek-v4-pro vs glm-5.3-flash | -30.0 | -30.0 | — |
| deepseek-v4-pro vs kimi-k3.1-pro | +30.0 | +30.0 | — |
| deepseek-v4-flash vs glm-5.4 | +20.0 | +20.0 | — |
| deepseek-v4-flash vs glm-5.3-flash | -10.0 | -10.0 | — |
| deepseek-v4-flash vs kimi-k3.1-pro | +50.0 | +50.0 | — |
| glm-5.4 vs glm-5.3-flash | -30.0 | -30.0 | — |
| glm-5.4 vs kimi-k3.1-pro | +30.0 | +30.0 | — |
| glm-5.3-flash vs kimi-k3.1-pro | +60.0 | +60.0 | — |

## 4. 对题目构成的敏感性（按题同步重采样，10000 次，种子 2026）

- F：均值 0.00，95% 区间 [0, 0]，P(F ≥ 1) = 0.000
- T：均值 0.00，95% 区间 [0, 0]

## 5. 判定（§5，机械确定）

未观察到严格反转。并列变化 0/36 对。

M1 ≥ 20% 的模型：无。

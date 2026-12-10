# 实验 1a：公开模型 × 两种评测口径（164 题）

口径见 MODELS_PLAN.md。两种口径同一评测器、同一环境，只差是否剥离 `main()`。结论限定于本次生成、该提示、该基准（每题只生成一次）。

## 1. 各模型

| 模型 | M1 正则命中 | 实际剥离 | 入口冲突 | 恢复通过 | 反向 | 原样 Pass@1 | 剥离 Pass@1 | 差值 pp | 截断/空 | 平均输出 / 思考 token |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.2-astra | 0（0.0%） | 0 | 0 | 0 | 0 | 156（95.1%） | 156（95.1%） | +0.0 | 0/0 | 145 / 1 |
| gpt-6-luna | 0（0.0%） | 0 | 0 | 0 | 0 | 103（62.8%） | 103（62.8%） | +0.0 | 0/0 | 604 / 437 |
| doubao-seed-2.1-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 67（40.9%） | 67（40.9%） | +0.0 | 0/0 | 703 / 513 |
| doubao-seed-2.1-lite | 0（0.0%） | 0 | 0 | 0 | 0 | 26（15.9%） | 26（15.9%） | +0.0 | 0/0 | 2463 / 2292 |
| deepseek-v4-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 67（40.9%） | 67（40.9%） | +0.0 | 0/0 | 1711 / 1524 |
| deepseek-v4-flash | 0（0.0%） | 0 | 0 | 0 | 0 | 77（47.0%） | 77（47.0%） | +0.0 | 0/0 | 2154 / 1990 |
| glm-5.4 | 0（0.0%） | 0 | 0 | 0 | 0 | 72（43.9%） | 72（43.9%） | +0.0 | 0/0 | 204 / 18 |
| glm-5.3-flash | 1（0.6%） | 1 | 1 | 1 | 0 | 54（32.9%） | 55（33.5%） | +0.6 | 4/0 | 837 / 534 |
| kimi-k3.1-pro | 0（0.0%） | 0 | 0 | 0 | 0 | 112（68.3%） | 112（68.3%） | +0.0 | 0/0 | 556 / 321 |

参照与补充（不计入 F、T、τ-b）：

| 模型 | M1 正则命中 | 实际剥离 | 入口冲突 | 恢复通过 | 反向 | 原样 Pass@1 | 剥离 Pass@1 | 差值 pp | 截断/空 | 平均输出 / 思考 token |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder-7B-Instruct（参照） | 13（7.9%） | 2 | 0 | 0 | 0 | 2（1.2%） | 2（1.2%） | +0.0 | 0/0 | — |
| deepseek-v4.1-flash（教师，补充） | 0（0.0%） | 0 | 0 | 0 | 0 | 113（68.9%） | 113（68.9%） | +0.0 | 2/0 | 2613 / 2439 |

## 2. 排序

- 严格反转 F = **0/36** 对；并列变化 T = **0/36** 对
- Kendall τ-b（原样 vs 剥离，9 个模型）= **1.000**

| 模型 | 原样通过 | 原样名次 | 剥离通过 | 剥离名次 |
|---|---|---|---|---|
| gpt-6.2-astra | 156 | 1 | 156 | 1 |
| kimi-k3.1-pro | 112 | 2 | 112 | 2 |
| gpt-6-luna | 103 | 3 | 103 | 3 |
| deepseek-v4-flash | 77 | 4 | 77 | 4 |
| glm-5.4 | 72 | 5 | 72 | 5 |
| doubao-seed-2.1-pro | 67 | 6 | 67 | 6 |
| deepseek-v4-pro | 67 | 6 | 67 | 6 |
| glm-5.3-flash | 54 | 8 | 55 | 8 |
| doubao-seed-2.1-lite | 26 | 9 | 26 | 9 |

## 3. 成对差值 D（后者 − 前者，pp）

| 模型对 | 原样 D | 剥离 D | 类别 |
|---|---|---|---|
| gpt-6.2-astra vs gpt-6-luna | -32.3 | -32.3 | — |
| gpt-6.2-astra vs doubao-seed-2.1-pro | -54.3 | -54.3 | — |
| gpt-6.2-astra vs doubao-seed-2.1-lite | -79.3 | -79.3 | — |
| gpt-6.2-astra vs deepseek-v4-pro | -54.3 | -54.3 | — |
| gpt-6.2-astra vs deepseek-v4-flash | -48.2 | -48.2 | — |
| gpt-6.2-astra vs glm-5.4 | -51.2 | -51.2 | — |
| gpt-6.2-astra vs glm-5.3-flash | -62.2 | -61.6 | — |
| gpt-6.2-astra vs kimi-k3.1-pro | -26.8 | -26.8 | — |
| gpt-6-luna vs doubao-seed-2.1-pro | -22.0 | -22.0 | — |
| gpt-6-luna vs doubao-seed-2.1-lite | -47.0 | -47.0 | — |
| gpt-6-luna vs deepseek-v4-pro | -22.0 | -22.0 | — |
| gpt-6-luna vs deepseek-v4-flash | -15.9 | -15.9 | — |
| gpt-6-luna vs glm-5.4 | -18.9 | -18.9 | — |
| gpt-6-luna vs glm-5.3-flash | -29.9 | -29.3 | — |
| gpt-6-luna vs kimi-k3.1-pro | +5.5 | +5.5 | — |
| doubao-seed-2.1-pro vs doubao-seed-2.1-lite | -25.0 | -25.0 | — |
| doubao-seed-2.1-pro vs deepseek-v4-pro | +0.0 | +0.0 | — |
| doubao-seed-2.1-pro vs deepseek-v4-flash | +6.1 | +6.1 | — |
| doubao-seed-2.1-pro vs glm-5.4 | +3.0 | +3.0 | — |
| doubao-seed-2.1-pro vs glm-5.3-flash | -7.9 | -7.3 | — |
| doubao-seed-2.1-pro vs kimi-k3.1-pro | +27.4 | +27.4 | — |
| doubao-seed-2.1-lite vs deepseek-v4-pro | +25.0 | +25.0 | — |
| doubao-seed-2.1-lite vs deepseek-v4-flash | +31.1 | +31.1 | — |
| doubao-seed-2.1-lite vs glm-5.4 | +28.0 | +28.0 | — |
| doubao-seed-2.1-lite vs glm-5.3-flash | +17.1 | +17.7 | — |
| doubao-seed-2.1-lite vs kimi-k3.1-pro | +52.4 | +52.4 | — |
| deepseek-v4-pro vs deepseek-v4-flash | +6.1 | +6.1 | — |
| deepseek-v4-pro vs glm-5.4 | +3.0 | +3.0 | — |
| deepseek-v4-pro vs glm-5.3-flash | -7.9 | -7.3 | — |
| deepseek-v4-pro vs kimi-k3.1-pro | +27.4 | +27.4 | — |
| deepseek-v4-flash vs glm-5.4 | -3.0 | -3.0 | — |
| deepseek-v4-flash vs glm-5.3-flash | -14.0 | -13.4 | — |
| deepseek-v4-flash vs kimi-k3.1-pro | +21.3 | +21.3 | — |
| glm-5.4 vs glm-5.3-flash | -11.0 | -10.4 | — |
| glm-5.4 vs kimi-k3.1-pro | +24.4 | +24.4 | — |
| glm-5.3-flash vs kimi-k3.1-pro | +35.4 | +34.8 | — |

## 4. 对题目构成的敏感性（按题同步重采样，10000 次，种子 2026）

- F：均值 0.01，95% 区间 [0, 0]，P(F ≥ 1) = 0.009
- T：均值 0.03，95% 区间 [0, 1]

## 5. 判定（§5，机械确定）

未观察到严格反转。并列变化 0/36 对。

M1 ≥ 20% 的模型：无。

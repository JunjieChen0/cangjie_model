# 实验 1a：执行记录与偏离说明

主结果见 `pub1a.md`（`scripts/bench/analyze_pub1a.py` 机械生成）。计划见 `MODELS_PLAN.md`（冻结提交 `3f6f78f`）。

## 执行（2026-12-10）

- 方舟 8 个模型（7 个主分析 + 教师）：Coding Plan 端点逐条调用，`reasoning_effort=low`，`max_tokens=16384`。
  先按顺序跑，豆包 2.1 lite 写到 65 题时停下，剩余 7 个模型改为并行（每个 4 并发）。断点续跑按 id 跳过已完成的题，
  各文件 164 条、无重复 id。
- OpenAI：Astra 走 Batch，分 5 批（40/40/40/40/4），每批提交前按「1.5 × 实测平均输出」估算并通过预算门槛；
  Luna 见下方偏离 1。
- 评分：腾讯云评测机，`scripts/bench/eval_pub1a.sh`，两种口径同一 `eval_cangjiebench.py`（sha256 与仓库一致）、同一静态 stdx 环境。
- 截断（记为失败，不重试）：GLM-5.3-flash 4 条，教师 2 条；其余模型 0 条。

## 一致性核对

- Qwen 参照（复用 `results/cangjiebench/cjb_base_HE.jsonl`）在新流水线下的原样判定与存档 `cjbres_base_HE.jsonl`
  **164 题逐条一致**（2/164 通过，与 REPORT.md 的 1.2% 相同）。
- `strip_main_1a.py` 在历史 26 个标签上复现 `unified_env.md` 的全部计数（见 MODELS_PLAN.md §4）。

## 偏离计划

1. **Luna 未走 Batch，改为标准接口逐条调用。** 第 1 批 Batch 提交后 20 多分钟停在 38/40（拖尾），为加快进度
   取消该批、**不下载也不使用**其中任何结果，164 题全部改由标准接口生成（`mode=standard`，标准价）。
   请求体与 Batch 相同（同一 `request_body`），只是调度方式不同；全部 Luna 记录来自同一种方式，没有混用。
2. 方舟由顺序执行改为并行执行：只影响速度，不影响请求内容。

## 花费（OpenAI，按响应 `usage` 计）

| 项 | 花费 |
|---|---|
| 冒烟：Astra / Luna（标准价） | $0.054 / $0.003 |
| 正式：Astra（Batch 五折） | $0.641 |
| 正式：Luna（标准价） | $0.054 |
| 已取消的 Luna Batch（结果未使用；按 40 条估） | 约 $0.005 |
| **合计** | **约 $0.76** |

方舟走 Coding Plan 额度，不计美元。

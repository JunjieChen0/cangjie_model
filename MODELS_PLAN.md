# 公开模型 × 两种评测口径 · 实验计划（1a）

> **状态：草稿，未冻结。** 冒烟测试（§6 第 1 步）完成后，补记 OpenAI 两个模型的 `resp_model`、定下补充模型的取舍，并提交冻结；
> 冻结提交须早于任何正式生成。若事后偏离本文，须在报告中逐条说明。

## 0. 为什么要做

论文目前的证据只来自我们自己的两种 SFT 配方：重复 `main()` 让 A/B 排序在 5 个种子中的 3 个反转。
审稿人最可能质疑的是外推性。本实验在**不训练任何模型**的前提下检验：
**只改变评测口径（原样 / 剥离 `main()`），公开模型之间的排名是否改变。**
无论结果如何都写进论文：有翻转则支持更广的结论；无翻转则界定现象的适用边界。

## 1. 已核实的前提（2026-12-10）

- `HumanEval_Cangjie.jsonl` 164 个测试驱动**每个恰含 1 个** `main()`；164 个 prompt 均不含 `main()`。
- 原样口径组装为 `code + "\n" + test`（`scripts/bench/eval_cangjiebench.py:80`），与论文附录 B 一致。
  因此模型只要自己再写一个 `main`，编译必然冲突。

## 2. 模型

### 主分析（10 个）

| 厂商 | 模型名 | 版本 ID（请求名） | 能否关闭思考 |
|---|---|---|---|
| OpenAI（官方 API） | gpt-6.2-astra | 官方只给别名，以响应 `model` 字段记录实际快照 | 不能（不接受 `none`） |
| OpenAI（官方 API） | gpt-6-luna | 同上 | 能 |
| 豆包 | doubao-seed-2.1-pro | `doubao-seed-2-1-pro-260915` | 能 |
| 豆包 | doubao-seed-2.1-lite | `doubao-seed-2-1-lite-260915` | 能 |
| DeepSeek | deepseek-v4-pro | `deepseek-v4-pro-ga-260813` | 能 |
| DeepSeek | deepseek-v4-flash | `deepseek-v4-flash-ga-260731` | 能 |
| 智谱 | glm-5.4 | `glm-5-4-261123` | 不能 |
| 智谱 | glm-5.3-flash | `glm-5-3-flash-260828` | 不能 |
| Kimi | kimi-k3.1-pro | `kimi-k3-1-pro-261024` | 不能 |
| Qwen | Qwen2.5-Coder-7B-Instruct（本文微调的起点） | 复用 `results/cangjiebench/cjb_base_HE.jsonl` | 无思考 |

- 方舟 7 个模型均已在 Coding Plan 端点上用上表 ID 调通（2026-12-10）。响应的 `model` 字段有时只返回去掉日期的短名
  （如 `doubao-seed-2-1-pro`），因此方舟模型的版本**以请求 ID 为准**，`resp_model` 仅作辅助记录。
- 不按「强 / 弱」分组，也不据此下结论；目的只是覆盖不同能力档次。
- Qwen 基座的生成设置与 API 模型不同（无思考、贪心、最多 1024 新 token）。这影响跨模型的绝对分数，
  **不影响**口径对比：每个模型的原样分与剥离分来自同一份输出。

### 补充（不进主分析，单独标注）

- `deepseek-v4.1-flash`（`deepseek-v4-1-flash-261017`）：SFT 数据的**教师模型**。可选。

### OpenAI 模型的选择

- 已取得官方 API。**只用官方端点，不使用中转站**（中转站无法确认实际模型与版本，读者无法复现）。
- 选 `gpt-6.2-astra`（官方旗舰）与 `gpt-6-luna`（官方定位的轻量模型），覆盖海外闭源模型的高、低两端。
  备选：`gpt-6.2-sol`（官方「日常编码」主力）。三者都支持 `reasoning_effort=low`。
- 经 Chat Completions 调用；GPT-6.2 不接受 `temperature`，按 §3 不传。
- 因已取得官方 API，OpenAI 模型从「补充」移入主分析。

### 排除及原因

| 模型 | 原因 |
|---|---|
| doubao-seed-evolving | 同一 ID 每周升级，不可复现 |
| kimi-k2.8-preview、kimi-k3 | 预览版 / 即将下线（2026-12-18） |
| deepseek-v4.1-flash-economy | 与 v4.1-flash 同权重 |
| doubao-seed-2.0-mini、glm-5.3 | 与已选模型同厂商且非同代；控制调用量 |
| minimax-m4 | Coding Plan 不支持（返回 `UnsupportedModel`）；改走 MiniMax 官方订阅需另改脚本，且限额每 5 小时 30.4 万 token、须分 2–5 个时段跑完，代价过高 |

## 3. 生成设置（所有 API 模型一致）

| 项 | 取值 |
|---|---|
| prompt | `scripts/bench/gen_cangjiebench.py` 的 `orig` 原文（`PROMPT_TMPL`，`extra` 为空），单轮 user 消息，无 system |
| 思考 | 开启，`reasoning_effort = "low"`（部分模型无法关闭思考，统一取 low 使参数一致） |
| max_tokens | 16384 |
| temperature | 不传，用各模型默认值（部分模型固定为 1） |
| 样本数 | 每题 1 个 |
| 评分输入 | 只用最终 `content`；`reasoning_content` 存档但不参与评分 |
| 代码提取 | 与现有流程相同（`eval_cangjiebench.py` 的 `extract_code`） |
| 截断 | `finish_reason = length` 或 `content` 为空，记为失败，不重试 |
| 失败重试 | 仅网络错误 / 5xx 重试，最多 3 次；HTTP 4xx 记录后停下排查 |
| 接口 | 方舟：Coding Plan 端点 `https://ark.cn-beijing.volces.com/api/coding/v3`（经 `ARK_AGENT_PLAN_BASE_URL` 指定），`chat/completions` 逐条调用。OpenAI：冒烟用标准 `chat/completions`；正式生成用 **Batch API**（同一请求体，端点 `/v1/chat/completions`，按官方价五折） |

**逐条存档字段**：`id`、`provider`、`model`（请求名）、`mode`（standard / batch）、`prompt_variant`、
`reasoning_effort`、`resp_model`（响应返回的版本）、`raw_output`（content）、`failed_content`、
`reasoning_content`、`generated_code`、`finish_reason`、`status`（ok / truncated / empty）、
`usage`（含思考 token）、`cost_usd`（仅 OpenAI）、`ts`（UTC ISO 时间戳）。
失败记录（truncated / empty）的 `raw_output` 与 `generated_code` 都置空、原文存 `failed_content`：
`eval_cangjiebench.py` 在 `generated_code` 为空时会回退到 `raw_output`，置空才能保证两种口径都判失败。
输出文件名：`cjb_pub_<模型简名>_HE.jsonl`，格式与现有 `cjb_*_HE.jsonl` 兼容，可直接喂给评测脚本。

**生成脚本**：`scripts/bench/gen_api_models.py`（prompt 从 `gen_cangjiebench.py` 源码读取，逐字一致）。

```bash
# 方舟（冒烟加 --limit 10）
python scripts/bench/gen_api_models.py run --provider ark --model glm-5-4-261123 \
  --bench HumanEval_Cangjie.jsonl --out cjb_pub_glm54_HE.jsonl
# OpenAI 冒烟（标准接口，花费上限默认 $10）
python scripts/bench/gen_api_models.py run --provider openai --model gpt-6.2-astra \
  --bench HumanEval_Cangjie.jsonl --limit 10 --out smoke_astra.jsonl
# OpenAI 正式：Batch
python scripts/bench/gen_api_models.py batch-prepare --model gpt-6.2-astra \
  --bench HumanEval_Cangjie.jsonl --requests req_astra.jsonl
python scripts/bench/gen_api_models.py batch-submit --requests req_astra.jsonl --state st_astra.json \
  --est-out-tokens <冒烟均值> --budget-usd <$10 − 已花费>
python scripts/bench/gen_api_models.py batch-status --state st_astra.json
python scripts/bench/gen_api_models.py batch-collect --state st_astra.json --bench HumanEval_Cangjie.jsonl --out cjb_pub_astra_HE.jsonl
```

退出码：0 全部完成；1 有题未完成（网络失败，重跑同一命令即续跑）；2 已停止（4xx 或花费上限），须排查。
Batch 中个别失败的题：用 `run --provider openai` 指向同一输出文件补跑（按 id 跳过已完成的题，记录 `mode=standard`、标准价）。

## 4. 评分与指标

**评分**（每个模型）：
1. 原样口径：`eval_cangjiebench.py`，环境与论文主结果相同。
2. 剥离口径：`strip_main_eval.py`，规则不改。
3. 统一环境复核：被剥离的程序用原样口径环境重评（同 `unified_env_prep.py` / `unified_env_run.sh`）。

**指标**：

| 代号 | 指标 | 定义 |
|---|---|---|
| M1 | 额外入口率 | `generated_code` 匹配 `\bmain\s*\(` 的条数 / 164 |
| P | Pass@1 | 原样、剥离两种口径各一个，及其差值（剥离 − 原样） |
| F | 排序翻转对数 | 45 对模型中，差值符号在两种口径下不同的对数（差值为 0 视为单独一类） |
| τ | 排名一致性 | 两种口径下 10 个模型排名的 Kendall τ |
| D | 成对差值 | 每对模型两种口径下的差值（pp）、配对 bootstrap 95% CI（10000 次，种子 2026）、McNemar 精确 p |

另报：每个模型的截断条数、平均输出 / 思考 token。

## 5. 判定规则（措辞随结果机械确定）

- **F ≥ 1**：写「评测口径会改变公开模型之间的排序（F/45 对）」，并列出翻转的模型对及其 D。
- **F = 0**：写「在这些模型上，口径只影响绝对分数，不改变排序」，并报告各模型 M1，作为现象的适用边界。
- 「大规模出现」沿用 SEEDS_PLAN：某模型 M1 ≥ 20%（≥ 33/164）。
- 补充模型（教师）的结果单独成表，不计入 F 和 τ。

## 6. 执行步骤

1. **冒烟测试**（每个模型 10 题，共约 90 次调用）：确认模型 ID 可用（OpenAI 另记录 `resp_model`；方舟以请求 ID 为准，见 §2）、
   `reasoning_effort=low` 生效、`content` 与 `reasoning_content` 分开返回；记录每题 token 用量与额度消耗，
   据此估算全量成本。任一模型异常（如思考过长频繁截断）在冻结前决定调参或剔除。冒烟输出不进入正式结果。
   **OpenAI 预算判定**（余额 $11）：按 gpt-6.2-astra 冒烟 10 题的平均输出 token（含思考）决定——
   ≤ 2,500：保持 Astra + Luna；> 2,500：改为 gpt-6.2-sol + Luna，或先充值再用 Astra。结论写进冻结提交。
2. **冻结**：在 §2 补记 OpenAI 两个模型的 `resp_model`，定下补充模型的取舍，提交本文件。
3. **正式生成**：9 个 API 模型 × 164 题 = 1476 次调用（补充模型另计）。
4. **评分**：腾讯云评测机，现有流水线。
5. **分析**：按 §4、§5 出结果；分析脚本在冻结后、看结果前写好。
6. **改稿**：据结果调整标题、摘要、引言。

## 7. 资源与成本（估算，以冒烟实测为准）

- 每次调用：输入约 300 token（最长约 3K）；输出约 1K–3K token（含 low 档思考）。
- 方舟 7 个模型合计：输入约 35 万，输出约 115 万–350 万 token；预留 10% 给冒烟与重试。
  走 Coding Plan 额度，实际用量以控制台为准。
- OpenAI 官方价（每百万 token，2026-12-10 定价页）：

  | 模型 | 标准 输入 / 输出 | Batch 输入 / 输出 |
  |---|---|---|
  | gpt-6.2-astra | $8 / $40 | $4 / $20 |
  | gpt-6.2-sol（备选） | $2 / $10 | $1 / $5 |
  | gpt-6-luna | $0.10 / $0.50 | $0.05 / $0.25 |

  估算（每题输入约 300、输出约 650–3,100 token）：Astra Batch $2.3–$10.4，Luna Batch 不到 $0.15，
  冒烟（标准价）$0.3–$1.3；合计约 $2.6–$11.8。预算 $11。
- 标准接口调用：生成脚本按每次返回的 `usage` 累计 OpenAI 花费，**达到 $10 即停止**并记录已完成的题号。
- Batch 一次性提交、无法中途按花费停止：提交前按冒烟实测均值估算费用，估算超过（$10 − 已花费）则不提交。
- API Key 由执行者在运行机上设为环境变量（方舟：`ARK_AGENT_PLAN_API_KEY`，并将 `ARK_AGENT_PLAN_BASE_URL` 设为上述 Coding Plan 端点；OpenAI：`OPENAI_API_KEY`），不写入仓库。

## 8. 已知限制（写进论文 Threats）

- 每题 1 个样本，部分模型温度不可控；随机性影响各模型绝对分数，不影响同一输出的两种口径对比。
- 统一用 low 档思考，不代表各模型的最佳成绩；本实验不比较模型能力。
- Qwen 基座与 API 模型生成设置不同。
- 只覆盖一个基准、一种语言。
- OpenAI 只提供别名、不承诺快照长期可用；以响应返回的 `model` 字段为准，日后可能无法按原版本复现。

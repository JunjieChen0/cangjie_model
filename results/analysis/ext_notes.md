# CangjieBench 公开归档重评：执行记录

## 写定

- 2026-12-11 00:30 CST 写定 `EXT_PLAN.md`，SHA-256 `64218351479c7d5fbb9d47b8c61ecea2464ba02aede9aa0719e7215eb3385fb9`。
- 分析脚本 `scripts/bench/analyze_ext.py` 写于任何外部数据评分之前。转换时只核对了题号数（56 个格子，每格 164 个唯一题号，`solution` 中没有代码围栏，1 条为空串）。
- 上游 `CangjieBench/HumanEval_Cangjie.jsonl` 的 SHA-256 与本仓库基准相同：`a30ed09a…82ea5f`。
- 评测机脚本哈希与仓库一致：`strip_main_eval.py` 392a551d…、`strip_main_1a.py` 6d849b40…、`eval_pub1a.sh` 72e8853c…、`eval_cangjiebench.py` 8c1c6f42…。

## 执行

- 00:35 上传 56 个格子到腾讯云 `~/cangjie-eval/ext/`，排在 F0 全量验证和 544 审计编译之后，顺序执行（`queue_after_f0.sh`）。
- 首轮 56 个格子全部 `EVAL_FAIL`（评测器报「没有可评测的条目」）：转换时 `id` 写成了字符串，评测器要求整数。此时尚无任何评分结果。修正 `analyze_ext.py convert`，改为 `int(r["id"])`，重新转换后，用 `find -delete` 删除远端旧产物，01:01 重新上传，并用 `setsid nohup` 重跑。
- 02:05 跑完 55 个格子。最后一格 `ext_c2c_agent_iFlow-Qwen3-Coder` 报「缺少文件」，原因是 Windows 写出的 `ext_tags.txt` 行尾带 `\r`（`od -c` 已确认），只影响最后一个标签。02:07 单独补跑，结果为 OK。
- 02:10 把 168 个评分产物（`res_pub_ext_*`、`*_strip`、`count_pub_ext_*`）拉回本地临时目录，只把派生统计写入 `results/analysis/ext.md`，不转存上游生成文本。

## 结果（详见 `ext.md`）

- 原样判定与上游 `passed` 逐题比对：56 格中 55 格 164/164 一致；Text_to_Code / Syntax_Constrained 的 Kimi-K2 为 163/164，其余全部一致。统一环境复现了上游评分。
- 10 个「任务 × 方法」设置中，2 个出现严格反转：
  - Code_to_Code / Syntax_Constrained：F = 4/15，τ-b = 0.467，P(F≥1) = 0.977。其中 gpt-5 的 M1 为 80 条，原样通过 73，剥离后 142。
  - Text_to_Code / Syntax_Constrained：F = 1/15，τ-b = 0.867，P(F≥1) = 0.844。
- RAG(Doc) 两个设置的 M1 分别为 85 和 66，但没有出现严格反转；Text_to_Code 一侧有 1 个并列变化。
- Direct、RAG(Code)、Agent 三类方法的 M1 合计 ≤ 1，排名完全不变。
- 所有格子的「反向」均为 0：剥离不会让原样通过的题失败。
- 按 EXT_PLAN §3，Syntax_Constrained 的参考文本中含有 main() 示例，方法间 M1 的差异只作描述，不作因果解释。
- 56 个 `count_pub_ext_*.json` 存入 `results/ext/`，字段为计数和通过题号，不含生成文本，供复算 `ext.md` 使用。

## 与上游判定不一致的 1 条（2026-12-11 补，导师意见 P0-2，事后分析）

- **位置**：Text_to_Code / Syntax_Constrained，Kimi-K2-Instruct-0905，题号 32（`find_zero`）。
- **判定**：上游 `passed=True`（`failure_kind=passed`，耗时约 29 s）；本环境原样为 `assert_failed`（`Exception: Test Failed!`），剥离口径为 `pass`。
- **原因**：候选代码用未设种子的 `Random()` 选牛顿迭代起点，测试结果随运行而变。候选不含 `main`（M1 不命中），剥离不改动源码，两种口径判定不同只是两次独立运行。
- **影响**：
  - 这一条被计入 Kimi-K2 在该设置下的「恢复 2」，实为非确定性，真实由剥离救回的只有 1 条。
  - 全部 56 格中「源码未被剥离改动、判定却变化」的只有这 1 条（逐格核对）。
  - 敏感性：在该设置 6 个模型中都去掉第 32 题重算（`analyze_ext.py report --from-counts results/ext --exclude-task ext_t2c_syntax:32`，输出 `ext_sens_t2c32.md`）：F 仍为 1/15（Qwen3-235B vs Qwen3-Coder，原样 86:70，剥离 87:88），T = 0，τ-b 不变；P(F≥1) 由 0.844 变为 0.816。其余 9 个设置不受影响。
- **复算**：新增的 `--from-counts` 选项只读 `results/ext/count_pub_ext_*.json` 与上游 records，重算结果与 `ext.md` 逐字一致，不需要评分产出或编译环境。
- **非确定性的直接证据**（2026-12-11 补）：在评测机上把该候选与第 32 题测试驱动拼成同一程序（SHA-256 前 16 位 `e80bc1e44084589d`，含上游生成文本，不入库），
  用与评测相同的编译选项编译一次，运行 50 次：20 次通过（退出码 0），30 次断言失败（退出码 1），无超时。
  脚本 `scripts/bench/repeat_run.py`，原始输出 `results/ext/kimi32_repeat.txt`。

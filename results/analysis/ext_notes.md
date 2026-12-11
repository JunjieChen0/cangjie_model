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

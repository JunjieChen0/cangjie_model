# CangjieBench 公开归档的配对重评计划

本计划在统计任何外部数据之前写定。写定时的 SHA-256 记入 `results/analysis/ext_notes.md`，此后只能追加「偏离」小节。
依据：导师意见 §8.2，即核查 CangjieBench 的公开归档，在不调用模型的前提下做配对重评。

## 1. 数据

- 来源：`github.com/cjhCoder7/CangjieBench`，提交 `68ed8f1cd96d5139a10de8da55561dcf7fd82dc3`。只稀疏检出 `Results/`、`Error_Analysis/`、`Prompts/` 三个目录，
  放在仓库外的 `D:\cangjie_ext\CangjieBench`，只当数据读取，不运行其中的任何代码。本仓库只保存派生统计，不转存上游的生成文本。
- 已核对：上游 `CangjieBench/HumanEval_Cangjie.jsonl` 与本仓库 `results/benchmark/HumanEval_Cangjie.jsonl` 的 SHA-256 相同。
- 范围：HumanEval 共 56 个格子。其中 48 个来自 {Text_to_Code, Code_to_Code} × {Direct, Syntax_Constrained, RAG(Code), RAG(Doc)} × 6 个模型，
  另外 8 个来自两种任务各 4 个 Agent 系统。每格 164 题，生成内容取 `solution` 字段。
  不纳入 `Python/`（不是仓颉）和 `Pass10/`（多样本）。
  不纳入 ClassEval：它的测试单独编译，入口冲突的形态与 HumanEval 不同。

## 2. 评分

- 评分方式与 1a 完全相同：统一环境（腾讯云 cjc 1.0.6，静态 stdx），用 `eval_pub1a.sh` 做原样与剥离两种口径，剥离规则为 `strip_main_1a.py prep`。
- 全部 9,184 份生成都在本环境重新评分。上游的 `passed` 判定只记录、不使用，报告中给出二者在原样口径下的一致率。

## 3. 指标（写定）

- 每格报告：M1（匹配 `\bmain\s*\(` 的条数）；原样与剥离两种口径的 Pass@1；恢复数与反向数；原样诊断中含 `function 'main' has overload conflicts` 的条数。
- 每个「任务 × 方法」设置内（6 个模型或 4 个系统），在两种口径之间做模型两两比较，报告严格反转数 F、并列变化数 T 和 Kendall τ-b。
  再按题同步重采样（10,000 次，种子 2026），得到 F 和 T 的分布以及 P(F≥1)。算法与 1a 相同。
- 描述性指标：各方法的 M1 合计。Syntax_Constrained 的参考文本里有 `main()` 示例（`Prompts/syntax_rule.md` 第 13、51 行），
  因此不同方法之间的 M1 差异只作描述，**不**据此推断这个示例导致了额外入口。

## 4. 解释（写定）

- 若某设置 F=0：写「该设置的存档生成在两种口径下未观察到严格反转」。
- 若 F≥1：报告发生反转的是哪一对模型、分差多大、由多少个恢复样本造成，不把结论外推到其他设置或模型。
- 结论只适用于这批存档生成、这个评测环境和这条剥离规则。上游生成时的解码设置以其论文为准，本文不复述。

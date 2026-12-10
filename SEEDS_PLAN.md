# 多种子 × 双 prompt 复现实验 · 预注册计划

> 2026-12-10 写定，**先于任何新数据**。分析脚本 `scripts/bench/seed_replication.py` 按本文口径实现；
> 若事后偏离本文，须在报告中逐条说明。

## 0. 为什么要做

1. **RQ2 只有一次反转**：原样 / 剥离两种口径下 A/B 排序相反的情形，目前只出现在 seed42 CPT+B。
2. **发现了一个混杂因素**：seed7 的 HumanEval 输出不是用主结果的 prompt 生成的。
   原 4090 实例上的 `gen_cangjiebench.py` 在 2026-12-09 05:22 被加入一行
   「**不要输出 main 函数** —— 测试代码会自己提供 main，重复定义会导致编译失败」，
   seed42 及其余条件在此之前生成（最晚 05:15），seed7 在此之后生成（06:18–07:11）。
   因此「seed7 只有 9 条带 `main()`」无法区分是种子还是 prompt 造成的。

## 1. 设计

| 因素 | 水平 |
|---|---|
| 训练种子 | 42、7（已有适配器）；1、2、3（新训） |
| 准入规则 | A（编译筛选）、B（行为筛选） |
| 生成 prompt | `orig`（主结果所用）、`nomain`（加上述一行），见 `gen_cangjiebench.py --prompt` |

- 全部 5 × 2 × 2 = 20 份 HumanEval-Cangjie 164 题输出；其中 4 份已存档（seed42×orig、seed7×nomain）。
- 参照：基座与 CPT zero-shot 各补一份 `nomain` 生成（`orig` 已存档）。
- **固定不变**：SFT 数据 `data/ab_a`、`data/ab_b`；从 `runs/cpt/final` 初始化 LoRA；
  3 epoch、max-len 1024、batch 2 × accum 4、lr 2e-4；贪心解码、最多 1024 新 token；
  cjc 1.0.6 + stdx 1.0.0.1；评测协议与 `eval_cangjiebench.py` / `strip_main_eval.py` 相同。
- 种子只影响训练数据顺序与 LoRA dropout（LoRA 权重由 CPT 适配器初始化，不随种子变）。
- 不做 ClassEval 与文档集：两者已证明不受该格式问题影响（CE 逐题 0 差异）。

### 环境一致性冒烟（开跑前，失败即停）

在同一实例上用存档适配器重生成 HumanEval 前 20 题，要求与存档输出**逐字一致**：
- `ab_b_cpt` × `orig` 对 `cjb_ab_b_cpt_HE.jsonl`
- `s7_b_cpt` × `nomain` 对 `cjb_s7_b_cpt_HE.jsonl`（同时验证 nomain 文本即 seed7 当时所用）

## 2. 指标（每个 种子 × prompt 单元）

| 代号 | 指标 | 定义 |
|---|---|---|
| M1 | 额外入口率 | A、B 各自输出中匹配 `\bmain\s*\(` 的条数 / 164 |
| M2 | 剥离挽回数 | A、B 各自「原样失败、剥离通过」的题数 |
| M3 | 排序改变 | 原样与剥离两种口径下 B−A 的符号不同（0 视为单独一类），**或**原样 McNemar p<0.05 而剥离 p≥0.05 |
| D | A/B 差值 | 两种口径下 B−A（pp）、配对 bootstrap 95% CI、McNemar 精确 p |

另报：同一适配器在 `orig` 与 `nomain` 下的 M1 与剥离 Pass@1（prompt 效应，配对）。

## 3. 判定规则（措辞随结果机械确定）

**RQ2 · 频率**：以 `orig` prompt 下 5 个种子中 M3 成立的个数 k 报告「k/5」。
- k ≥ 2：写「在同一训练配方下可复现（k/5 个种子）」。
- k = 1：写「存在性证明；在 5 个种子中出现 1 次」，不写「系统性」。
- 「大规模出现」= 某组 M1 ≥ 20%（≥ 33/164）。

**RQ2 · 提示规避**：`nomain` 下若所有 10 个 SFT 单元 M1 < 10% 且 M3 均不成立，写「声明接口可规避」；
否则写出未规避的单元数。另报 `nomain` 对剥离 Pass@1 的影响（避免「规避了冲突但能力下降」被漏报）。

**种子 vs prompt**：比较 seed42、seed7 在两种 prompt 下的 M1。若同一 prompt 下两种子 M1 相近、
同一种子两 prompt 下差异大，则归因于 prompt；反之归因于种子；两者都大则如实写「两者皆有」。

**RQ3**：主分析 = `orig` prompt、剥离口径，5 个种子合并，按题聚类重抽样（一次抽题、带出全部种子），
10000 次、随机种子 2026；另报 McNemar（种子×题堆叠）与 B>A 的种子个数。`nomain` 合并作次要分析。
措辞：CI 跨 0 → 「未检测到差异，可排除大于 [CI 上界] 的收益」；CI 不跨 0 → 报告方向与大小。

**RQ1（SFT 侵蚀）**：报告 `orig` 剥离口径下 10 个 SFT 单元中低于 CPT（66/164）的个数，及合并 SFT−CPT 差。

## 4. 产物命名

新生成文件统一带 prompt 标记：`cjb_<cond>_{orig|nm}_HE.jsonl`（cond = `ab_a_cpt`、`s7_b_cpt`、
`sd1_a_cpt`、`cpt`、`base` …；评测 tag 即 `<cond>_{orig|nm}`）。已存档的 `cjb_ab_*_cpt_HE.jsonl` 即 seed42×orig，
`cjb_s7_*_cpt_HE.jsonl` 即 seed7×nomain。评测结果同名加 `cjbres_` / `cjbres_stripped_` 前缀。

## 5. 预算

GPU（原 RTX 4090 实例）约 6.5 小时：冒烟 5 分钟；补齐 2×2 与参照 6 次生成约 75 分钟；
新种子 6 次训练（各约 28 分钟）+ 12 次生成（各约 12.5 分钟）约 5.3 小时。
评测在 tencent-deeptest 上 CPU 并行进行。

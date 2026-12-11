# 仓颉（Cangjie）代码模型特化实验

Qwen2.5-Coder-7B-Instruct + LoRA，在仓颉语料（2,092 个文件，过滤前按字符估算约 1030 万 token）上继续预训练（CPT），
再用教师模型合成、由 `cjc` 编译器验证的 SFT 数据做指令微调。
主实验是一个等预算消融：同一候选池、同一 token 预算，只改**答案准入规则**（不做任务配对，比较的是准入策略的整体差异）。

> 完整报告：[REPORT.md](REPORT.md)。文中所有 Pass@1 均为 `cjc` 编译 + 运行 + 断言判定的实测值。

## 结论

| # | 结论 | 关键数字 |
|---|---|---|
| 1 | CPT 是低资源语言特化的首要手段 | HumanEval Pass@1 **1.2% → 40.2%**（33 倍），2,092 个文件（过滤前估算 10.3M token）、2 epoch LoRA |
| 2 | 两种答案准入规则在五个种子中**未见稳定优势** | CPT 条件 5 个训练种子合并 B−A **+0.6pp**（按题聚类 95% CI [−2.9, +4.1]），逐种子 −8.5 至 +9.8pp，B 更好的种子 2/5；不作等效结论 |
| 3 | SFT 倾向于侵蚀 CPT 已获得的能力，与筛选方式无关 | 10 个单元中 9 个低于 CPT zero-shot，均值 **−6.0pp**（CI [−12.2, +0.2]） |
| 4 | 格式契约失配会让结果静默归零 | 原样与剥离评分间，**5 个种子中 3 个 A/B 排序反转、1 个显著性判定改变**（M3 4/5）；seed42 CPT+B 真实 35.4% 被压到 14.0%；prompt 声明接口后 M3 为 0/5，代价是剥离口径合并 −1.6pp（CI [−3.0, −0.1]）（限于当前基座、CPT 检查点、SFT 数据与评测集） |

## 实验设计

- **A 组**（编译筛选）：候选只需 `cjc` 编译通过。
- **B 组**（行为筛选）：候选还必须通过行为测试（stdout 与预期一致）。
- 两组从同一候选池出发，B ⊂ A，A 按 token 预算下采样，报告 4032 / 4037 条，797K / 782K token（差 1.95%，配平时含 82 条验证集；训练部分 781K / 767K）。
- CPT 条件用 5 个训练种子（42、7、1、2、3）重复整套 A/B 训练，每个适配器在两种生成 prompt（主结果 / 声明「不要输出 main」）下各评测一次；
  设计先于数据写定，见 [SEEDS_PLAN.md](SEEDS_PLAN.md)，明细 `results/analysis/seed_replication.md`。

## 结果（剥离模型输出中的 `main()` 后）

| 模型 | 文档集 62 | HumanEval 164 | ClassEval 84 |
|---|---|---|---|
| 基座 zero-shot | 0.0% | 1.2% | 0.0% |
| **CPT zero-shot** | 0.0% | **40.2%** | 6.0% |
| 基座 + A | 0.0% | 25.6% | 7.1% |
| 基座 + B | 0.0% | 28.7% | 7.1% |
| CPT + A（seed42；5 种子均值） | 1.6% | 29.9%；33.9% | 4.8% |
| CPT + B（seed42；5 种子均值） | 0.0% | 35.4%；34.5% | 9.5% |

## 仓库结构

```
REPORT.md                  最终报告（结论、A/B 对照、种子方差、局限）
data/
  canonical_corpus.md      去重后的语料组成（2,146 文件 / 263,395 代码行）
  corpus_inventory.*       各仓库盘点
  dedup_report.*           跨仓库去重
  verifiable_samples.*     文档可执行样例盘点（789 条候选）
  api_index.jsonl          API 符号索引（1,466 个符号，供教师模型参照）
  ab_a/ ab_b/              A/B 两组 SFT 训练集（实际训练用，4032 / 4037 条）
  ab_main/ ab_pre/         分组中间产物
  sft_old/                 早期 SFT 数据（sftold 臂）
kaggle_dataset/            CPT 语料（2,092 条）+ 早期 SFT 数据 + 100 条文档评测集
notebooks/                 Kaggle 单卡冒烟测试
scripts/
  clone_corpus.sh          浅克隆 8 个公开仓库
  inventory.py dedup.py canonical_corpus.py find_verifiable.py
  build_kaggle_dataset.py
  synth/                   两阶段独立采样、A/B 分组、教师模型客户端
  modelscope/              训练、生成、调度脚本
  bench/                   评测协议、汇总、统计检验、格式诊断
results/
  benchmark/               HumanEval-Cangjie 164 / ClassEval-Cangjie 84 / 文档集 100
  cangjiebench/            cjb_*（模型原始输出）、cjbres_*（逐题判定）、gen_*（生成记录）
  docset/                  文档集 62 条评测
  stripped/                剥离 main() 后的复核结果
  synth/                   4,768 个任务 / 约 39 万候选的合成产物与日志
  logs/train4090/          训练日志（loss、吞吐、显存）
corpus/clone.log           语料克隆记录（raw 目录不入库）
```

## 数据来源与授权

派生数据保留上游授权，署名清单见 [kaggle_dataset/README.md](kaggle_dataset/README.md)。

| 来源仓库 | 授权 | 用途 |
|---|---|---|
| [Cangjie/cangjie_runtime](https://gitcode.com/Cangjie/cangjie_runtime) | Apache-2.0 | stdlib 源码、标准库 API 文档 |
| [Cangjie/cangjie_stdx](https://gitcode.com/Cangjie/cangjie_stdx) | Apache-2.0 | stdx 源码与 API 文档 |
| [Cangjie/cangjie_compiler](https://gitcode.com/Cangjie/cangjie_compiler) | Apache-2.0 | 编译器单元测试 |
| [Cangjie/cangjie_docs](https://gitcode.com/Cangjie/cangjie_docs) | CC BY 4.0 | 语言开发指南、工具文档 |
| [Cangjie/CangjieCorpus](https://gitcode.com/Cangjie/CangjieCorpus) | CC BY 4.0 | 鸿蒙 API 文档（仅取 `ohos/`） |

评测基准为 CangjieBench（ESEM 2026，Cheng et al.，DOI 10.4230/LIPIcs.ESEM.2026.44）：
HumanEval-Cangjie 164 题 + ClassEval-Cangjie 84 题。

## 复现

环境：仓颉 SDK 1.0.6（`cjc`）+ `cangjie_stdx` 1.0.0.1；`torch` 2.5.1 / `transformers` 4.46.3 /
`peft` 0.13.2；bf16 基座 + fp32 适配器，不量化。环境准备见 `scripts/modelscope/setup.sh`。

```bash
# 1. 语料
bash scripts/clone_corpus.sh
python scripts/inventory.py && python scripts/dedup.py
python scripts/canonical_corpus.py && python scripts/find_verifiable.py
python scripts/build_kaggle_dataset.py

# 2. 合成（需要 cjc 与火山方舟密钥，见 scripts/synth/ark_client.py 文件头）
python scripts/synth/build_api_index.py --corpus corpus/raw --out data/api_index.jsonl
export ARK_AGENT_PLAN_API_KEY=...
python scripts/synth/synthesize_indep.py --index data/api_index.jsonl \
    --out results/synth/indep_s111.jsonl --stdx-dir <stdx 目录>

# 3. A/B 分组
python scripts/synth/build_ab_groups.py --inputs results/synth/indep_s111.jsonl \
    results/synth/indep_s222.jsonl results/synth/indep_s333.jsonl results/synth/aliyun/indep_aliyun.jsonl \
    --out-dir data/ab_main --mode policy --seed 42 --tokenizer <基座模型路径>   # 输入顺序有关
python scripts/synth/split_ab.py data/ab_main/sft_Apolicy.jsonl data/ab_a     # 4032 train + 82 eval
python scripts/synth/split_ab.py data/ab_main/sft_Bpolicy.jsonl data/ab_b     # 4037 train + 82 eval

# 4. CPT（2 epoch，切块 1024）
python scripts/modelscope/train.py --data-dir kaggle_dataset --mode cpt \
    --max-len 1024 --epochs 2 --out-dir runs/cpt

# 5. SFT（3 epoch，从 CPT 适配器初始化）
python scripts/modelscope/train.py --data-dir data/ab_a --mode sft --epochs 3 \
    --init-adapter runs/cpt/final --out-dir runs/ab_a_cpt

# 6. 生成 + 评测
python scripts/bench/gen_cangjiebench.py --adapter runs/ab_a_cpt/final/adapter \
    --bench results/benchmark/HumanEval_Cangjie.jsonl --out runs/cjb_ab_a_cpt_HE.jsonl
python scripts/bench/eval_cangjiebench.py --gen runs/cjb_ab_a_cpt_HE.jsonl \
    --bench results/benchmark/HumanEval_Cangjie.jsonl --stdx-dir <stdx 目录>

# 7. 汇总 / 检验 / 诊断（在 results/cangjiebench 下运行）
python scripts/bench/summarize.py
python scripts/bench/analyze.py --prefix cjbres
python scripts/bench/diag_main.py          # 按输出是否含 main() 分组
python scripts/bench/strip_main_eval.py --tags cpt ab_b_cpt --stdx-dir <stdx 目录>
```

`gen_cangjiebench.py --prompt orig`（默认）为主结果所用 prompt；`--prompt nomain` 多一行「不要输出 main 函数」，
输出带 `prompt_variant` 字段。早期 seed7 存档（`cjb_s7_*_cpt_HE.jsonl`）是 nomain 生成的，见 REPORT §2.2c。
多种子分析：`python scripts/bench/seed_replication.py > results/analysis/seed_replication.md`；
评测脚本 `scripts/bench/eval_tags.sh`，GPU 编排 `scripts/modelscope/seeds_more.sh`。

## 产物与完整性

- `results/` 下为评测原始产物；`MANIFEST.sha256` 记录全部入库文件的 SHA-256。
- LoRA 适配器不入库，论文所用的 23 个已在 Zenodo 公开（DOI [10.5281/zenodo.25087236](https://doi.org/10.5281/zenodo.25087236)），每个适配器一个 zip，文件名与本仓库的条件名一一对应：
  `cpt`、`ab_a_base`、`ab_b_base`；Std 的 `{ab,s7,sd1,sd2,sd3}_{a,b}_cpt`；Fn 的 `fn{42,7,1,2,3}_{a,b}_cpt`。
  同一记录中的 `ADAPTERS.md` 给出每个适配器的实验条件与权重 SHA-256。早期条件 `sft_old`、`sftold_cpt` 论文未使用，未公开。

## 已知问题

1. **文档样例集不可用作主指标**：62 条通过参考解验证的样例对所有模型几乎全 0%，且 100 条原始样例中
   38% 的参考解本身跑不通。
2. **ClassEval 生成上限 1024 token**：参考解 90 分位为 1080，约 15% 题目不可达；组间比较不受影响，
   绝对分数被压低。
3. **多种子仅覆盖 CPT 条件的 HumanEval**：基座的 +3.0pp、ClassEval 的 +4.8pp 仍是单种子结果。
4. ~~A/B 分组依赖当时候选池快照~~ **已关闭（2026-12-10）**：按上方第 3 步的命令，可从仓库内 4 个候选池
   逐字节重建 `data/ab_main` 与 `data/ab_a`、`data/ab_b` 的 train / eval（内容、顺序、样本数、token 数均一致），
   见 `results/analysis/ab_rebuild.md`。早先的 4114 / 4119 是拆出 82 条验证集之前的池大小。
   `results/synth/synthk_4090/` 是训练机上 K 候选合成的另一批产物，不是 A/B 的输入。
5. **SFT 数据分布与 HumanEval 不匹配**（合成任务是「复现 demo」，基准是「补全函数」），
   结论 3 不能外推为「SFT 在所有分布上无效」。

## 引用

```bibtex
@inproceedings{cheng2026cangjiebench,
  title     = {CangjieBench: ...},
  booktitle = {ESEM},
  year      = {2026},
  doi       = {10.4230/LIPIcs.ESEM.2026.44}
}
```

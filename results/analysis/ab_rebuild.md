# A/B 训练集复建记录（2026-12-10）

目的：确认实际入训的 `data/ab_a`、`data/ab_b` 能否从仓库内的候选池逐条重建（README 已知问题 4）。

## 流程

```bash
python scripts/synth/build_ab_groups.py \
    --inputs results/synth/indep_s111.jsonl results/synth/indep_s222.jsonl \
             results/synth/indep_s333.jsonl results/synth/aliyun/indep_aliyun.jsonl \
    --out-dir data/ab_main --mode policy --seed 42 --tokenizer <Qwen2.5-Coder-7B-Instruct 路径>
python scripts/synth/split_ab.py data/ab_main/sft_Apolicy.jsonl data/ab_a
python scripts/synth/split_ab.py data/ab_main/sft_Bpolicy.jsonl data/ab_b
```

- 输入为 4 个独立采样候选池，**顺序有关**（去重保留先出现者）；只有上述顺序能复现 B 池。
- token 配平用的分词器与训练所用 `tokenizer.json` 相同（sha256 `9c5ae00e…7fdafa`）。本次在无 transformers 的
  机器上以 `tokenizers` 0.23.3 加载同一文件计数，结果与历史文件逐字节一致，说明计数无差异。
- `build_ab_groups.py` 在 Windows 上写出 CRLF 换行；去掉 `\r` 后与入库文件逐字节一致。`split_ab.py` 固定写 LF。

## 比对结果

| 项 | A | B |
|---|---|---|
| 输入任务（按 task_hash 去重） | 4,768 | 4,768 |
| 候选池（按 code_hash 去重） | 5,579（compile_ok） | 4,119（behavior_ok） |
| token 配平后 `ab_main` | 4,114 条，**逐字节一致** | 4,119 条，**逐字节一致** |
| 全池 token（instruction+output） | 797,516 | 781,948（差 1.95%） |
| `sft_train` 内容与顺序 | 4,032 条，**逐字节一致** | 4,037 条，**逐字节一致** |
| `sft_eval` | 82 条，**逐字节一致** | 82 条，**逐字节一致** |
| train 内输出去重 | 4,032 / 4,032 | 4,037 / 4,037 |
| train token（instruction+output） | 781,268 | 767,054 |
| A 中行为一致的样本 | 3,015 / 4,114（73.3%） | — |

## 结论

A/B 训练集可由仓库内候选池逐条重建，复现缺口关闭。历史上「重建得到 4114 / 4119 而非 4032 / 4037」
的差异来自两处：README 的命令漏了 `results/synth/aliyun/indep_aliyun.jsonl`，以及拆出 82 条验证集的
步骤未入库（现为 `scripts/synth/split_ab.py`）。

`results/synth/synthk_4090/`（K 候选合成的另一批产物）**不是** A/B 训练集的输入：
`ab_main` 的 8,233 条输出全部能在上述 4 个 indep 文件中找到来源。

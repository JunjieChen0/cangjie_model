---
base_model: Qwen/Qwen2.5-Coder-7B-Instruct
library_name: peft
license: apache-2.0
language:
- zh
- en
tags:
- cangjie
- lora
- code-generation
- peft
---

# 仓颉（Cangjie）代码模型 · LoRA 适配器合集

Qwen2.5-Coder-7B-Instruct 在约 1030 万 token 仓颉语料上做过继续预训练（CPT），
以及若干条指令微调（SFT）分支。本仓库保存 9 个最终适配器（LoRA r=16 / α=32，7 个投影层，fp32）。

底座一律为 [Qwen/Qwen2.5-Coder-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct)。
完整实验与结论见 GitHub：[JunjieChen0/cangjie_model](https://github.com/JunjieChen0/cangjie_model)；
英文说明与复现步骤见其中的 `README.md` / `REPORT.md`。

## 子目录

| 子目录 | 含义 |
|---|---|
| `cpt/` | 仅继续预训练，2 epoch |
| `sft_old/` | 基座 + 早期合成数据 SFT（旧数据臂） |
| `sftold_cpt/` | CPT + 早期合成数据 SFT（旧数据臂） |
| `ab_a_base/` | 基座 + A 组（编译筛选）SFT |
| `ab_b_base/` | 基座 + B 组（行为筛选）SFT |
| `ab_a_cpt/` | CPT + A 组 SFT（seed 42） |
| `ab_b_cpt/` | CPT + B 组 SFT（seed 42） |
| `s7_a_cpt/` | CPT + A 组 SFT（seed 7） |
| `s7_b_cpt/` | CPT + B 组 SFT（seed 7） |

## 用法

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

base = "Qwen/Qwen2.5-Coder-7B-Instruct"
tok = AutoTokenizer.from_pretrained(base)
model = AutoModelForCausalLM.from_pretrained(base, torch_dtype="bfloat16", device_map="auto")
model = PeftModel.from_pretrained(model, "<本仓库>/cpt")
```

## 评测（HumanEval-Cangjie 164 题，Pass@1，剥离输出中的 `main()` 后计算）

| 条件 | Pass@1 |
|---|---|
| 基座 zero-shot | 1.2% |
| `cpt` | **40.2%** |
| `ab_a_base` / `ab_b_base` | 25.6% / 28.7% |
| `ab_a_cpt` / `ab_b_cpt`（seed42） | 29.9% / 35.4% |
| `s7_a_cpt` / `s7_b_cpt`（seed7） | 31.7% / 29.3% |

两种准入规则（编译通过 vs 还要求行为正确）在两个随机种子下差异方向相反，
合并 328 题后 +1.5pp、p=0.649 —— 无可检测差异。

## 训练数据授权

语料派生自公开仓库，保留上游授权：cangjie_runtime / cangjie_stdx / cangjie_compiler
（Apache-2.0），cangjie_docs / CangjieCorpus（CC BY 4.0）。详见 GitHub 仓库 `README.md`。

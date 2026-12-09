# Cangjie 训练数据包

由 `scripts/build_kaggle_dataset.py` 生成，全部为实测数据。

## 署名（CC BY 4.0 要求）

本数据集派生自以下公开仓库，保留原始授权：

| 来源仓库 | 授权 | 用途 |
|---|---|---|
| [Cangjie/cangjie_runtime](https://gitcode.com/Cangjie/cangjie_runtime) | Apache-2.0 | stdlib 源码与标准库 API 文档 |
| [Cangjie/cangjie_stdx](https://gitcode.com/Cangjie/cangjie_stdx) | Apache-2.0 | stdx 源码与 API 文档 |
| [Cangjie/cangjie_compiler](https://gitcode.com/Cangjie/cangjie_compiler) | Apache-2.0 | 编译器单元测试 |
| [Cangjie/cangjie_docs](https://gitcode.com/Cangjie/cangjie_docs) | CC BY 4.0 | 语言开发指南、工具文档 |
| [Cangjie/CangjieCorpus](https://gitcode.com/Cangjie/CangjieCorpus) | CC BY 4.0 | 鸿蒙 API 文档 |

## 文件

| 文件 | 记录数 | 说明 |
|---|---|---|
| `cpt/cpt_corpus.jsonl` | 2,092 | 继续预训练语料，每行一个源文件 |
| `sft/sft_train.jsonl` | 134 | 指令微调训练集 |
| `sft/sft_eval.jsonl` | 20 | 指令微调验证集 |
| `benchmark/cangjie_eval.jsonl` | 100 | 留出评测集，含期望 stdout |

## 评测集构成

评测项必须包含 `main()` 入口，否则无法用执行结果判定。未加此过滤前，
候选样例里约一半是 API 签名或说明性代码片段。

| 属性 | 条数 |
|---|---|
| 总数 | 100 |
| 输出确定性 | 81 |
| 输出非确定性（PID/时间/随机/地址） | 19 |
| 平台受限（Linux/macOS 专属） | 3 |

`deterministic=false` 的条目在算 pass@1 时应单独统计或做输出归一化，
否则会把「输出正确但含可变值」误判为失败。

## 去污染

评测集 100 条样本的源文件已从 CPT 语料中剔除（53 个文件），
另有 0 个文件因正文包含评测样本代码而被剔除。

## 用法

在 Kaggle Notebook 中把本数据集挂载到 `/kaggle/input/`，然后：

```python
import json
rows = [json.loads(l) for l in open("/kaggle/input/cangjie/cpt/cpt_corpus.jsonl", encoding="utf-8")]
```

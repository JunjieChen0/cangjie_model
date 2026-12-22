# 复现说明

论文中的表格分两级复现。表号按当前论文稿，S 开头的表在补充材料中。第 0 级只用仓库内的存档记录，不需要仓颉 SDK、GPU 或任何 API；第 1 级重新编译、运行候选代码，需要下面记录的 SDK 环境。
所有文件的 SHA-256 见 `MANIFEST.sha256`（`sha256sum -c MANIFEST.sha256` 校验）。

## 第 0 级：从存档记录复算（Python 3.10+，numpy、scipy）

在仓库根目录运行，输出与 `results/analysis/` 下的同名文件逐字一致（`audit_main544.md` 末尾有一节手工追加的核查要点，不由脚本生成）。
存档报告是在 Windows 上生成的，换行为 CRLF，并按原样入库（`.gitattributes` 为 `* -text`）；在 Linux/macOS 上比对时请忽略行尾 `\r`，例如 `diff --strip-trailing-cr` 或 `cmp <输出> <(tr -d '\r' < <存档>)`。

| 论文内容 | 命令 | 对照文件 |
|---|---|---|
| RQ2/RQ3 五种子 A/B（Table 6、8、S1） | `python scripts/bench/seed_replication.py` | `seed_replication.md` |
| D_s、MAE、跨种子区间、Holm、M3-sym（Table 5、S2） | `python scripts/bench/seed_stats_extra.py` | `seed_stats_extra.md` |
| A/B 排名反转的事后参照（Table S11） | `python scripts/bench/reversal_reference.py` | `reversal_reference.md` |
| Fn 对照（Table 4、S5） | `python scripts/bench/analyze_fn.py --dir results/fn` | `fn.md` |
| Fn 逐种子表、Fn−Std 区间、Std/Fn 的 MAE 对比（事后） | `python scripts/bench/fn_stats_extra.py --dir results/fn` | `fn_stats_extra.md` |
| API 模型（Table 9） | `python scripts/bench/analyze_pub1a.py --dir results/pub1a` | `pub1a.md` |
| 544 匹配样本审计（Table S7） | `python scripts/bench/audit_main544.py classify --items results/audit_main544/audit_items.jsonl --diag results/audit_main544/audit_diag.jsonl` | `audit_main544.md` |
| Fn 匹配样本审计 | `python scripts/bench/audit_main544.py classify --items results/audit_fn/audit_items.jsonl --diag results/audit_fn/audit_diag.jsonl` | `audit_fn.md` |
| API 模型匹配样本审计 | `python scripts/bench/audit_main544.py classify --items results/audit_pub1a/audit_items.jsonl --diag results/audit_pub1a/audit_diag.jsonl` | `audit_pub1a.md` |
| M1 漏检检查（3,720 条未匹配输出） | `python scripts/bench/miss_check.py` | `miss_check.md` |
| 人工审核一致性（审核完成后） | `python scripts/bench/review.py stats [--consensus results/audit_review/consensus.csv]` | 规程见 `results/audit_review/PROTOCOL.md` |
| 公开归档重评（Table 10、S9） | 见下 | `ext.md` |

公开归档需要上游 CangjieBench 仓库在提交 `68ed8f1cd96d5139a10de8da55561dcf7fd82dc3` 的检出（下称 `$UPSTREAM`），
脚本只读取其中的格子列表与上游 `passed` 标签；本仓库的逐题判定在 `results/ext/count_pub_ext_*.json`（`pass_orig_ids`、`pass_strip_ids`）：

```
python scripts/bench/analyze_ext.py report --src "$UPSTREAM/Results" --from-counts results/ext
python scripts/bench/analyze_ext.py report --src "$UPSTREAM/Results" --from-counts results/ext --exclude-task ext_t2c_syntax:32
```

第二条是 `ext_notes.md` 记录的事后敏感性分析（去掉唯一一条与上游判定不一致的非确定性样本），对照 `ext_sens_t2c32.md`。
该样本的重复运行证据见 `results/ext/kimi32_repeat.txt`（第 1 级：`scripts/bench/repeat_run.py <程序> 50`，需在评测机环境下运行）。
公开归档的审计样本（`audit_items`、`audit_diag`）含上游生成文本，不入库；`results/audit_review/ext_rows.jsonl` 为其派生分类。

## 第 1 级：重新编译评分

### 环境（论文全部评分所用）

| 项目 | 版本 / 校验 |
|---|---|
| 系统 | Ubuntu，Linux 6.8.0 x86_64；Python 3.12.3 |
| 仓颉编译器 | `cjc` 1.0.6（cjnative，target x86_64-unknown-linux-gnu）；`bin/cjc` SHA-256 前 16 位 `3a08afe65dcaf1d2` |
| 扩展库 stdx | `linux_x86_64_llvm`，`package.json` 版本 1.0.0.1；`static/stdx` 下 34 个 `.a` 按字节序路径排序（`LC_ALL=C sort`）后拼接的 SHA-256 前 16 位 `5c32738cfa075f5b`（按 `en_US.UTF-8` 排序则为 `708929dc7ff5fa22`，早期记录用的是这个值） |
| 基准 | `results/benchmark/HumanEval_Cangjie.jsonl`，SHA-256 前缀 `a30ed09a`（与上游同名文件相同） |

SDK 与 stdx 二进制不随仓库分发，请从仓颉官方渠道获取上表对应版本（Linux x86_64），用上表哈希核对。

```
export STDX=<stdx 解压目录>/linux_x86_64_llvm
export CANGJIE_HOME=<SDK 目录>/cangjie
export LD_LIBRARY_PATH=$STDX/dynamic/stdx:$CANGJIE_HOME/lib:$CANGJIE_HOME/runtime/lib/linux_x86_64_cjnative
```

原样与剥离两种口径的统一链接环境核查见 `results/analysis/unified_env.md`。

### 命令

- 生成文件 → 两种口径的逐题判定：把 `eval_cangjiebench.py`、`strip_main_eval.py`、`strip_main_1a.py`、`eval_pub1a.sh`、基准与 `cjb_pub_<tag>_HE.jsonl` 放进一个**新的空目录**，运行 `bash eval_pub1a.sh <tag> …`（已有产出会被跳过）。
  `eval_pub1a.sh` 用 `CJC`（默认 `$CANGJIE_HOME/bin/cjc`）指定编译器。提交 `e69a1ba` 中的版本未传 `--cjc`，评测器会回落到 `/opt/cangjie/cangjie/bin/cjc`；SDK 不在该路径时，请用之后的版本，或在两条 `eval_cangjiebench.py` 命令后补上 `--cjc "$CANGJIE_HOME/bin/cjc"`。
- 公开归档：`python scripts/bench/analyze_ext.py convert --src "$UPSTREAM/Results" --out <dir>`，在评测机上对 `ext_tags.txt` 中的标签运行 `eval_pub1a.sh`（`ext_tags.txt` 的行尾须为 LF），再用 `report --dir <dir>` 生成报告。
- 审计：`audit_main544.py prep`（本地；`--source archive|fn|ext|pub1a`）→ `compile`（评测机）→ `classify`（本地）。人工审核清单与屏蔽材料：`review.py freeze --ext-dir <公开归档审计目录> --packet-dir <仓库外目录>`，生成的文件哈希应与 `results/audit_review/freeze.json` 一致。

## 不在仓库中的内容

- LoRA adapter 权重：不放在 Git 仓库中，归档在 Zenodo（见下文「公开访问」）。共 23 个，即 CPT 1 个、从基座训练的 SFT 2 个、Std SFT 10 个、Fn SFT 10 个，每个一个 zip（`adapter_<条件>.zip`）；`ADAPTERS.md` 给出每个 adapter 对应的实验条件和 SHA-256。
- 仓颉 SDK 与 stdx 二进制（见上）。
- 上游 CangjieBench 的生成文本与标签：按上游提交号获取，本仓库只存派生统计与通过题号。
- 新的 API 生成需要各提供方的访问权限；论文结果只用存档输出。

## 公开访问

- 代码与数据仓库：<https://github.com/JunjieChen0/cangjie_model>
- 固定版本归档（仓库快照与 LoRA 权重）：Zenodo，DOI [10.5281/zenodo.25525273](https://doi.org/10.5281/zenodo.25525273)（快照对应标签 `v1.1`）
- 许可证：代码采用 MIT（`LICENSE`），数据、结果与权重采用 CC BY 4.0（`LICENSE-DATA.md`）

论文 Data and code availability 一节引用的提交号即标签 `v1.1` 所指的提交（`git rev-parse v1.1^{commit}`）。

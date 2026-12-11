# 恢复样本审核（导师第二轮意见 P0-1）

- 审核规程、范围、标注定义与升级规则见 **`PROTOCOL.md`**（正式审核前冻结）。
- 清单、屏蔽材料与一致性统计：`scripts/bench/review.py`；冻结记录：`freeze.json`。
- 自动初筛：`scripts/bench/audit_main544.py`（prep → 评测机 compile → classify）。**人工审核已完成**（结果见文末「人工审核结果」）。

## 自动初筛结果（全部 445 条候选）

| 样本集 | M1 匹配 | 重新编译与存档判定一致 | 恢复样本 | 恢复样本目标函数保留 | E6 | E8 | 报告 |
|---|---|---|---|---|---|---|---|
| archive | 544 | 544/544 | 140 | 140/140 | 2 | 5 | `results/analysis/audit_main544.md` |
| fn | 226 | 226/226 | 90 | 90/90 | 0 | 5 | `results/analysis/audit_fn.md` |
| ext | 334 | 334/334 | 195 | 195/195 | 0 | 7 | `results/analysis/audit_ext.md` |
| pub1a | 14 | 14/14 | 1 | 1/1 | 0 | 0 | `results/analysis/audit_pub1a.md` |

- 所有恢复样本中，被删片段都不含目标函数定义。
- ext 中剥离后仍含 `main(` 的只有 1 条（T2C Syntax_Constrained，ERNIE-4.5 #32），属于 E5（原样中已有语法错误），不影响任何计数。
- pub1a 的 14 条中有 13 条来自参考模型 Qwen2.5-Coder，剥离前后都失败。
- 公开归档中唯一与上游判定不一致的样本（T2C Syntax_Constrained，Kimi-K2 #32）不含 `main(`，不在审核集内。
  - 它的非确定性已有直接证据：同一编译产物运行 50 次，20 次通过、30 次断言失败（`results/ext/kimi32_repeat.txt`）。
  - 详见 `results/analysis/ext_notes.md`。

## 机制观察（描述性，未做因果检验）

Fn 输出的残留入口写法与 Std 不同：

| 样本 | M1 匹配 | 其中写成 `func main(` |
|---|---|---|
| Std SFT（archive 中的 adapter 输出） | 513 | 0 |
| Fn，orig | 203 | 196 |
| Fn，nomain | 23 | 23 |
| 公开归档 | 334 | 6 |

- 因此 Fn 恢复样本原样编译时的首个错误都是 `'main' declaration doesn't need 'func' keyword`（90/90），而不是重载冲突；226 条中只有 3 条的诊断含 `function 'main' has overload conflicts`。
- 剥离删除的仍是多出的入口声明，恢复机制相同。但论文描述 Fn 的残留匹配时，宜写「extra entry declarations」，不宜写「duplicate-entry conflicts」。
- 这种写法与训练目标中 `func runTask()` 的声明形式一致，但本研究没有检验这一解释。

## 漏检检查（原实验 3,720 条未匹配输出，全量）

- **代码中含 `main` 一词的**：只有 8 条，都是第 162 题，位置都是题面注释里的 URL（`…/blob/main/src/md5.cj`），不是声明。
- **存档诊断中提到 `'main'` 或 `overload conflicts` 的**：共 8 条。
  - 7 条是第 162 题候选的括号未闭合，编译器在测试驱动的 `main` 处报错；
  - 1 条（sd1_b_cpt_nm #155）是 `evenOddCount` 自身的重载冲突。
- **结论**：仓颉的入口声明必须含 `main(`（可带空白或 `func` 前缀），M1 的正则 `\bmain\s*\(` 已经覆盖，所以不存在漏检的重复入口。这是全量检查，不需要抽样。

## 人工审核结果（301 条，两位作者独立标注后协商）

- 原始标注：`reviewer_A.csv`、`reviewer_B.csv`（提交后未改动）；共识：`consensus.csv`。
- 协商前一致性：`agreement.md`（按样本集 × Tier × 维度给出一致率、κ、混淆矩阵；维度包括 deletion、mechanism、e6_origin、final_cat）。
  - 共 6 处分歧：mechanism 4 处（原实验 Tier 1，A 判 entry_plus、B 判 entry_only），final_cat 2 处（E8，A 判 unclassifiable、B 判 E3）。
  - mechanism 一致率 0.971，但 κ = 0.000，原因是类别极不均衡；须与混淆矩阵一起报告。
- 共识与升级判断：`consensus_stats.md`。
  - 4 条改为 entry_plus（测试未覆盖的潜在逻辑缺陷，不影响任何判定），2 条维持 E3。
  - 所有恢复样本的删除均正确，没有 other 或 uncertain；Tier 2 未触发升级。
- 证据边界：entry_only 表示审核中**未发现**其他相关问题，不表示已证明不存在。

## 备注中驱动问题的事后核实（不属于 P0-1，不改变任何标签）

审核者 B 在部分条目的 `notes` 中记了 `driver_defect:`。逐项核实如下：

| 备注 | 涉及条目 | 核实方法 | 结论 |
|---|---|---|---|
| 测试驱动用多字符单引号字面量（如 `'john'`）传 String 参数 | 31 条备注（29 条恢复样本、2 条 E8：R190、R223），涉及第 2、6、7、11、12、14、15、17、22、28、29、81 等题 | 在评测机上用 cjc 1.0.6 编译运行 `let s: String = 'john'`，比较 `s == "john"`、`s.size == 4`；另编译 `let c: Rune = r'x'` | **不成立**：仓颉中单引号多字符是合法的 String 字面量，Rune 字面量写作 `r'x'`（两者均已实测）；且其中 29 条恢复样本剥离后通过了测试，驱动能正常编译运行 |
| R154：驱动只传 1 个实参，源码 `monotonic` 定义为 2 参 | 第 57 题 | 对照题面签名 | **不是驱动缺陷**：题面签名为 `func monotonic(l: ArrayList<Int64>): Bool`，驱动与题面一致；是候选代码偏离了题面 |
| R194：驱动调用 `max_element`，源码定义为 `maxElement` | 第 35 题 | 对照题面签名 | **不是驱动缺陷**：题面签名为 `func max_element(...)`，驱动与题面一致；是候选代码改了函数名 |

- 结论：本次审核没有发现 HumanEval-Cangjie 测试驱动的缺陷，论文中不应据这些备注声称驱动有问题。
- R154、R194 是 E6 样本，剥离前后都失败，上述问题与任何计数无关。

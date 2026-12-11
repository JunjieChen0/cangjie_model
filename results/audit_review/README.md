# 恢复样本审核（导师第二轮意见 P0-1）

- 审核规程、范围、标注定义与升级规则见 **`PROTOCOL.md`**（正式审核前冻结）。
- 清单、屏蔽材料与一致性统计：`scripts/bench/review.py`；冻结记录：`freeze.json`。
- 自动初筛：`scripts/bench/audit_main544.py`（prep → 评测机 compile → classify）。**人工审核由两位作者独立进行，尚未开始。**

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

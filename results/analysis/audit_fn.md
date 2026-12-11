# 544 个入口匹配样本的机制审计

由 `scripts/bench/audit_main544.py` 生成。统一环境（腾讯云，cjc 1.0.6，静态 stdx）重新编译原样与剥离两个程序，保留完整诊断。分类依据剥离后首个错误信息，是自动初筛。

分类规则修订一次（首次运行后、人工复核前）：匹配前抹去引号内标识符（原先 `undeclared identifier 'remove_duplicates'` 因名字含 duplicate 被误归 E2）；调用参数错误（missing/extra argument、parameter list）归入 E4，泛型缺类型实参归入 E3。判定与计数不受影响。

- 样本 226；重编判定与存档判定（原样、剥离）同时一致：226/226
- 原样诊断含 `function 'main' has overload conflicts`：3；剥离后仍含：0
- 被改动 226；原样中就没有目标函数（模型改了函数名）24；目标函数在剥离后仍存在 202/202（原样中存在者）；被删片段含目标函数定义 0；剥离后仍含 `main(` 0

## 分类

| 类别 | 含义 | 数量 |
|---|---|---|
| E1 | 冲突解除且通过 | 90 |
| E2 | 仍有重复入口或其他重复声明 | 0 |
| E3 | 类型错误 | 33 |
| E4 | 未定义符号、API 或调用参数错误 | 65 |
| E5 | 原样中已存在的其他语法错误 | 15 |
| E6 | 剥离后新出现的语法错误（候选误删） | 0 |
| E7 | 能编译但测试失败或超时 | 18 |
| E8 | 无法可靠归类 | 5 |
| U | 剥离规则未改动 | 0 |

剥离后仍编译失败的改动样本 118 个；出现原样诊断中没有的新错误 100 个（cjc 可能在首批错误后停止报告，新错误不一定由剥离引入）。

### 各类首个错误信息（前 5 种，引号内名称已抹去）

- E3：mismatched types（18）；invalid binary operator '…' on type '…' and '…'（13）；cannot convert a floating-point literal to type '…'（1）；cannot convert an integer literal to type '…'（1）
- E4：undeclared identifier '…'（36）；extra argument given for parameter list '…' in call（8）；'…' is not a member of struct '…'（6）；undeclared type name '…'（5）；missing argument prefix '…' for named parameter（4）
- E5：expected declaration, found keyword '…'（6）；expected identifier, found '…'（2）；expected identifier or pattern after '…', found keyword '…'（1）；expected '…' in lambda expression, found '…'（1）；expected operator or end of expression, found '…'（1）
- E8：cannot assign to immutable value（4）；the expression for numeric type conversion must have a numeric type（1）

## 人工复核清单

导师要求两位作者独立复核。逐条记录（含是否保留目标函数、删除行数、新错误）见 `--dump` 输出，源码见 items 文件。

- 全部恢复样本（E1）：90 个；自动检查：目标函数保留 90/90，被删片段含目标函数 0
- E6：0 个
- E8：5 个：fn2_a_cpt_nm#44，fn2_b_cpt_nm#113，fn2_b_cpt_orig#44，fn3_a_cpt_orig#59，fn7_a_cpt_orig#59

# 544 个入口匹配样本的机制审计

由 `scripts/bench/audit_main544.py` 生成。统一环境（腾讯云，cjc 1.0.6，静态 stdx）重新编译原样与剥离两个程序，保留完整诊断。分类依据剥离后首个错误信息，是自动初筛。

分类规则修订一次（首次运行后、人工复核前）：匹配前抹去引号内标识符（原先 `undeclared identifier 'remove_duplicates'` 因名字含 duplicate 被误归 E2）；调用参数错误（missing/extra argument、parameter list）归入 E4，泛型缺类型实参归入 E3。判定与计数不受影响。

- 样本 544；重编判定与存档判定（原样、剥离）同时一致：544/544
- 原样诊断含 `function 'main' has overload conflicts`：490；剥离后仍含：7
- 被改动 526；原样中就没有目标函数（模型改了函数名）137；目标函数在剥离后仍存在 389/389（原样中存在者）；被删片段含目标函数定义 0；剥离后仍含 `main(` 0

## 分类

| 类别 | 含义 | 数量 |
|---|---|---|
| E1 | 冲突解除且通过 | 140 |
| E2 | 仍有重复入口或其他重复声明 | 0 |
| E3 | 类型错误 | 66 |
| E4 | 未定义符号、API 或调用参数错误 | 246 |
| E5 | 原样中已存在的其他语法错误 | 30 |
| E6 | 剥离后新出现的语法错误（候选误删） | 2 |
| E7 | 能编译但测试失败或超时 | 37 |
| E8 | 无法可靠归类 | 5 |
| U | 剥离规则未改动 | 18 |

剥离后仍编译失败的改动样本 349 个；出现原样诊断中没有的新错误 9 个（cjc 可能在首批错误后停止报告，新错误不一定由剥离引入）。

### 各类首个错误信息（前 5 种，引号内名称已抹去）

- E3：mismatched types（33）；invalid binary operator '…' on type '…' and '…'（22）；cannot convert an integer literal to type '…'（4）；unable to infer generic argument of this function（3）；generic type should be used with type argument（2）
- E4：undeclared identifier '…'（143）；undeclared type name '…'（34）；'…' is not a member of struct '…'（24）；missing argument prefix '…' for named parameter（12）；extra argument given for parameter list '…' in call（12）
- E5：unclosed delimiter: '…'（13）；expected '…', found '…'（6）；expected expression after '…', found keyword '…'（3）；expected identifier or pattern after '…', found keyword '…'（2）；expected '…' or '…', found '…'（1）
- E6：expected declaration, found '…'（2）
- E8：cannot assign to immutable value（2）；the expression for numeric type conversion must have a numeric type（1）；types UInt8 and Int64 of the two branches of this '…' expression mismatch（1）；lambda capturing mutable variables needs to be called directly（1）

## 人工复核清单

导师要求两位作者独立复核。逐条记录（含是否保留目标函数、删除行数、新错误）见 `--dump` 输出，源码见 items 文件。

- 全部恢复样本（E1）：140 个；自动检查：目标函数保留 140/140，被删片段含目标函数 0
- E6：2 个：ab_a_cpt#35，ab_a_cpt#57
- E8：5 个：ab_b_cpt#113，sd1_b_cpt_orig#59，sd2_b_cpt_orig#11，sd2_b_cpt_orig#13，sd3_a_cpt_orig#9

## 人工核查要点（手工追加，2026-12-11）

- **E6 的 2 条（ab_a_cpt#35、#57）**：模型输出的 `main()` 里有多余的 `}}}`，大括号本就不配平，剥离规则按括号配对找 `main` 结尾时提前截断，留下残片。
  原样口径下两条已经编译失败，剥离前后都判失败，判定不变。归为「源码本身畸形导致剥离不完整」，不是剥离误删合法代码。
- **改了函数名的 137 条**：原样输出中没有基准要求的函数名（如 `filter_by_substring` 被写成 `filterBySubstring`）。
  剥离后 111 条为 E4（其中 57 条的首个错误就是测试调用的目标函数未声明），13 条 E3，12 条 E5，1 条 E6，没有一条恢复。
  这是「入口冲突之外的第二种接口不匹配」，剥离入口无法修复。
- **目标函数保留**：在原样中有目标函数的 389 条改动样本里，剥离后目标函数全部保留；被删片段都不含目标函数定义。
- **召回检查**（此前完成）：在 3,720 条不匹配 `\bmain\s*\(` 的存档输出中，原样诊断含 `function 'main' has overload conflicts` 的为 0 条，
  说明 M1 正则没有漏掉入口冲突。
- 140 条 E1 的源码与剥离结果仍需两位作者独立人工复核（导师 §7.2），本报告只提供自动初筛。

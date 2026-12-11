# 544 个入口匹配样本的机制审计

由 `scripts/bench/audit_main544.py` 生成。统一环境（腾讯云，cjc 1.0.6，静态 stdx）重新编译原样与剥离两个程序，保留完整诊断。分类依据剥离后首个错误信息，是自动初筛。

分类规则修订一次（首次运行后、人工复核前）：匹配前抹去引号内标识符（原先 `undeclared identifier 'remove_duplicates'` 因名字含 duplicate 被误归 E2）；调用参数错误（missing/extra argument、parameter list）归入 E4，泛型缺类型实参归入 E3。判定与计数不受影响。

- 样本 334；重编判定与存档判定（原样、剥离）同时一致：334/334
- 原样诊断含 `function 'main' has overload conflicts`：262；剥离后仍含：0
- 被改动 334；原样中就没有目标函数（模型改了函数名）2；目标函数在剥离后仍存在 332/332（原样中存在者）；被删片段含目标函数定义 0；剥离后仍含 `main(` 1

## 分类

| 类别 | 含义 | 数量 |
|---|---|---|
| E1 | 冲突解除且通过 | 195 |
| E2 | 仍有重复入口或其他重复声明 | 0 |
| E3 | 类型错误 | 17 |
| E4 | 未定义符号、API 或调用参数错误 | 41 |
| E5 | 原样中已存在的其他语法错误 | 62 |
| E6 | 剥离后新出现的语法错误（候选误删） | 0 |
| E7 | 能编译但测试失败或超时 | 12 |
| E8 | 无法可靠归类 | 7 |
| U | 剥离规则未改动 | 0 |

剥离后仍编译失败的改动样本 127 个；出现原样诊断中没有的新错误 3 个（cjc 可能在首批错误后停止报告，新错误不一定由剥离引入）。

### 各类首个错误信息（前 5 种，引号内名称已抹去）

- E3：mismatched types（9）；invalid binary operator '…' on type '…' and '…'（8）
- E4：'…' is not a member of struct '…'（14）；undeclared identifier '…'（9）；can not find package '…'（4）；no matching function for operator '…' function call（4）；'…' is not a member of class '…'（4）
- E5：expected '…' after '…', found '…'（18）；expected '…', found '…'（16）；expected pattern, found keyword '…'（7）；expected expression after '…', found '…'（5）；expected '…' in lambda expression, found keyword '…'（3）
- E8：cannot assign to immutable value（3）；lambda capturing mutable variables needs to be called directly（1）；invalid subscript operator [] on type '…' with index type '…'（1）；match case cannot be empty（1）；rune literal may only contain one character（1）

## 人工复核清单

导师要求两位作者独立复核。逐条记录（含是否保留目标函数、删除行数、新错误）见 `--dump` 输出，源码见 items 文件。

- 全部恢复样本（E1）：195 个；自动检查：目标函数保留 195/195，被删片段含目标函数 0
- E6：0 个
- E8：7 个：ext_c2c_ragdoc_gpt-5#8，ext_c2c_syntax_gpt-5#95，ext_c2c_syntax_gpt-5#156，ext_c2c_syntax_Qwen3-Coder-480B-A35B-Instruct#13，ext_c2c_syntax_Qwen3-Coder-480B-A35B-Instruct#22，ext_t2c_ragdoc_ERNIE-4.5-300B-A47B#91，ext_t2c_ragdoc_gpt-5#139

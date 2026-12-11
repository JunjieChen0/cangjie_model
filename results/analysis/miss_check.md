# M1 漏检检查（原实验，全量）

由 `scripts/bench/miss_check.py` 生成。范围：26 个存档 HumanEval 输出中不匹配 `\bmain\s*\(` 的 3720 条。

## 代码中出现 `main` 一词：8 处

| 标签 | 题号 | 所在行 |
|---|---|---|
| ab_a_base | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| ab_b_base | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| base | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| base_nm | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| cpt | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| cpt_nm | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| s7_a_cpt | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |
| s7_a_cpt_orig | 162 | `Md5 class is copied from https://gitcode.com/tlada/MD5-cj/blob/main/src/md5.cj` |

## 存档诊断提到 `'main'` 或重载冲突：8 条

| 标签 | 题号 | 判定 | 相关错误 |
|---|---|---|---|
| ab_a_base | 162 | compile_error | expected expression after ',', found keyword 'main' |
| ab_a_cpt_nm | 162 | compile_error | expected expression after ',', found keyword 'main' |
| ab_b_base | 162 | compile_error | expected expression after ',', found keyword 'main' |
| s7_a_cpt | 162 | compile_error | expected expression after ',', found keyword 'main' |
| s7_a_cpt_orig | 162 | compile_error | expected expression after ',', found keyword 'main' |
| sd1_b_cpt_nm | 155 | compile_error | function 'evenOddCount' has overload conflicts |
| sd2_a_cpt_nm | 162 | compile_error | expected expression after ',', found keyword 'main' |
| sd2_b_cpt_nm | 162 | compile_error | expected expression after ',', found keyword 'main' |

逐条判读见 `results/audit_review/README.md`「漏检检查」。

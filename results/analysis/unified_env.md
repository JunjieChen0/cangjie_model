# 统一链接环境复核（HumanEval，原样 vs 剥离）

## 问题

原样口径由 `eval_cangjiebench.py` 评测。它只链接静态 stdx（`-L static/stdx`）。
剥离口径由 `strip_main_eval.py` 评测。它的链接搜索路径依次为 `dynamic/stdx`、`static/stdx` 和运行时库目录。
两个口径的链接环境因此不同。审稿人可以提出一个替代解释：两种口径之间的判定差异，部分来自链接环境，而不是来自剥离 `main()`。

## 检查 1：剥离脚本未改动的程序（只读，用存档结果）

26 份 HumanEval 输出共 4264 条。输出中不含 `\bmain\s*\(` 的有 3720 条，剥离脚本不会改动它们。
这 3720 条在两条评测路径下的通过与否**0 处不一致**。失败类别有 2 条不同（`ab_b_base` 与 `sd3_a_cpt_orig` 的第 89 题：
原样为 assert_failed，剥离为 compile_error），不影响 Pass@1。

含 `main(` 的 544 条在原样口径下**全部编译失败**，没有一条通过。其中 487 条的错误信息是 `main` 重载冲突。

## 检查 2：剥离后程序在原样口径环境下重评（2026-12-10，腾讯云）

把这 544 条用 `strip_main`（与 `strip_main_eval.py` 中的函数相同）剥离，得到程序。其中 526 条被实际剥离，18 条 `strip_main` 不改动，按原样评测。
然后用**原样口径的评测器与环境**重评：同一个 `eval_cangjiebench.py`，服务器副本与仓库版本 sha256 一致；`--stdx-dir linux_x86_64_llvm/static/stdx`；环境变量与 `eval_tags.sh` 相同。

| 剥离口径（原记录） → 原样口径环境（本次） | 条数 |
|---|---|
| pass → pass | 140 |
| compile_error → compile_error | 367 |
| assert_failed → assert_failed | 37 |
| **不一致** | **0** |

544 条逐条一致，细分判定也全部相同。逐标签的通过数也全部相同，例如 seed42 CPT+B 两边都是 35/90。

## 结论

两条评测路径的链接环境不同，但在全部 4264 条输出上，通过与否没有任何差异。
3720 条未改动的程序，两条路径的通过与否一致（失败类别 2 条不同）；544 条剥离后的程序，在原样口径环境下重评，
结果与原记录一致，失败类别也一致。
因此，原样与剥离口径之间的 Pass@1 差异完全来自是否剥离 `main()`，与链接环境无关，报告中所有剥离口径数字不变。
依赖细分失败类别的结论应使用同一个评测器。

## 复现

```bash
python scripts/bench/unified_env_prep.py <repo> <outdir>   # 生成 23 个 cjb_<tag>_HE.jsonl（只含 544 条，代码已剥离）
# 在评测目录放入上述文件、eval_cangjiebench.py、HumanEval_Cangjie.jsonl 后：
bash scripts/bench/unified_env_run.sh                     # 产出 res_<tag>_HE.jsonl
```

结果存档于 `results/unified_env/res_<tag>_HE.jsonl`（23 个标签；另有 3 个标签不含 `main(`，因此没有对应文件）。

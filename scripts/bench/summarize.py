#!/usr/bin/env python3
"""汇总所有评测结果，输出最终对比表。

数据来源：
  文档集   gen_<tag>.jsonl / gen_<tag>.jsonl（eval_exec.py 产出，verdict 含 pass_masked）
  HumanEval cjbres_<tag>_HE.jsonl（eval_cangjiebench.py 产出）
  ClassEval cjbres_<tag>_CE.jsonl

同时统计编译率（pass + assert_failed + wrong_output + runtime_error 等「编译成功」的比例），
因为编译率与 Pass@1 的分离本身就是论文要报告的现象。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(".")

MODELS = [
    ("基座 zero-shot", "base"),
    ("CPT zero-shot", "cpt"),
    ("基座 + SFT(旧)", "sftold"),
    ("CPT + SFT(旧)", "sftold_cpt"),
    ("基座 + A(编译筛选)", "ab_a_base"),
    ("基座 + B(行为筛选)", "ab_b_base"),
    ("CPT + A(编译筛选)", "ab_a_cpt"),
    ("CPT + B(行为筛选)", "ab_b_cpt"),
]

# 这些 verdict 表示「编译成功」（无论行为对错）
COMPILED = {"pass", "pass_masked", "assert_failed", "wrong_output",
            "runtime_error", "run_timeout"}


def read_rows(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.open(encoding="utf-8"):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def stats(p: Path, n_expected: int) -> tuple[str, int, int, int]:
    """返回 (decisive, passed, compiled, total)。total 取实际行数。"""
    rows = read_rows(p)
    if not rows:
        return "未生成", 0, 0, 0
    total = len(rows)
    passed = sum(1 for r in rows if r.get("verdict") in ("pass", "pass_masked"))
    compiled = sum(1 for r in rows if r.get("verdict") in COMPILED)
    note = "" if total >= n_expected else f"{total}/{n_expected}"
    return note, passed, compiled, total


def pct(a: int, b: int) -> str:
    return f"{100*a/b:.1f}%" if b else "—"


def main() -> int:
    print("# 仓颉特化模型 · 最终评测汇总\n")
    print("口径：`文档集` 为 62 条通过参考解验证的文档样例（stdout 比对）；"
          "`HumanEval/ClassEval` 为 CangjieBench（断言测试）。"
          "编译率 = 编译成功的比例（含行为错误）。\n")
    print("| 模型 | 文档集 Pass@1 | 文档集 编译率 | HumanEval Pass@1 | HumanEval 编译率 "
          "| ClassEval Pass@1 | ClassEval 编译率 |")
    print("|---|---|---|---|---|---|---|")

    for label, tag in MODELS:
        d = stats(ROOT / f"gen_{tag}.jsonl", 62)
        dp, dc, dt = d[1], d[2], d[3]
        h = stats(ROOT / f"cjbres_{tag}_HE.jsonl", 164)
        c = stats(ROOT / f"cjbres_{tag}_CE.jsonl", 84)
        cells = [
            pct(dp, dt), pct(dc, dt),
            pct(h[1], h[3]) + (f" ({h[0]})" if h[0] else ""),
            pct(h[2], h[3]),
            pct(c[1], c[3]) + (f" ({c[0]})" if c[0] else ""),
            pct(c[2], c[3]),
        ]
        print(f"| {label} | " + " | ".join(cells) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())

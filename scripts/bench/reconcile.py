#!/usr/bin/env python3
"""统一评分口径与敏感性分析（不重新生成，只读已存档的逐题记录）。

1. HumanEval：同一批 164 条输出按两种口径复评——原样 vs 剥离模型额外生成的顶层 main()。
   报告各条件的通过数、A/B 配对差值与 95% 区间（配对 bootstrap）、McNemar p。
2. ClassEval：保留 84 题结果，另剔除参考解自检失败的两题（id=12、id=35）重算，
   检查结论是否依赖这两题。

用法（在仓库根目录）：
    python scripts/bench/reconcile.py
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAW = Path("results/cangjiebench")
STRIP = Path("results/stripped")
REF_CE = Path("results/benchmark/cjb_ref_ce.jsonl")

HE_TAGS = [
    ("基座 zero-shot", "base"),
    ("CPT zero-shot", "cpt"),
    ("CPT+A（seed42）", "ab_a_cpt"),
    ("CPT+B（seed42）", "ab_b_cpt"),
    ("CPT+A（seed7）", "s7_a_cpt"),
    ("CPT+B（seed7）", "s7_b_cpt"),
]


def load(path: Path) -> dict[str, bool]:
    if not path.exists():
        sys.exit(f"缺少文件：{path}")
    return {str(json.loads(l)["id"]): json.loads(l)["verdict"] == "pass"
            for l in path.open(encoding="utf-8") if l.strip()}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, int, float]:
    ids = sorted(set(a) & set(b))
    n01 = sum(1 for i in ids if a[i] and not b[i])
    n10 = sum(1 for i in ids if b[i] and not a[i])
    k = n01 + n10
    p = 1.0 if k == 0 else min(1.0, 2 * sum(math.comb(k, i)
                                            for i in range(min(n01, n10) + 1)) / 2 ** k)
    return n01, n10, len(ids), p


def boot_delta(a: dict[str, bool], b: dict[str, bool],
               n: int = 10000, seed: int = 2026) -> tuple[float, float]:
    ids = sorted(set(a) & set(b))
    rnd = random.Random(seed)
    d = []
    for _ in range(n):
        s = [rnd.choice(ids) for _ in ids]
        d.append((sum(b[i] for i in s) - sum(a[i] for i in s)) / len(s))
    d.sort()
    return d[int(0.025 * n)], d[int(0.975 * n)]


def pair_line(label: str, proto: str, a: dict[str, bool], b: dict[str, bool],
              n: int) -> str:
    ka, kb = sum(a.values()), sum(b.values())
    n01, n10, nn, p = mcnemar(a, b)
    lo, hi = boot_delta(a, b)
    return (f"| {label} | {proto} | {ka} | {kb} | {100 * (kb - ka) / nn:+.1f}pp | "
            f"[{100 * lo:+.1f}, {100 * hi:+.1f}] | {n01} | {n10} | {p:.4f} |")


def humaneval() -> None:
    raw = {t: load(RAW / f"cjbres_{t}_HE.jsonl") for _, t in HE_TAGS}
    st = {t: load(STRIP / f"cjbres_stripped_{t}_HE.jsonl") for _, t in HE_TAGS}

    print("# HumanEval-Cangjie 统一评分口径（164 题）\n")
    print("| 条件 | 原样通过 | 剥离通过 | 剥离 Pass@1 [95% Wilson] |")
    print("|---|---|---|---|")
    for label, t in HE_TAGS:
        kr, sr = sum(raw[t].values()), sum(st[t].values())
        lo, hi = wilson(sr, 164)
        print(f"| {label} | {kr} | {sr} | {100 * sr / 164:.1f}% [{100 * lo:.0f}–{100 * hi:.0f}] |")

    print("\n## A/B 配对差值\n")
    print("| 种子 | 评分 | A | B | 差 | 差 95% CI | 仅A过 | 仅B过 | McNemar p |")
    print("|---|---|---|---|---|---|---|---|---|")
    for seed, a, b in (("seed42", "ab_a_cpt", "ab_b_cpt"),
                       ("seed7", "s7_a_cpt", "s7_b_cpt")):
        print(pair_line(seed, "原样", raw[a], raw[b], 164))
        print(pair_line(seed, "剥离", st[a], st[b], 164))

    print("\n## 两种子合并（328 题，剥离口径）\n")
    ma, mb = {}, {}
    for i, v in st["ab_a_cpt"].items():
        ma["42:" + i] = v
        mb["42:" + i] = st["ab_b_cpt"][i]
    for i, v in st["s7_a_cpt"].items():
        ma["7:" + i] = v
        mb["7:" + i] = st["s7_b_cpt"][i]
    ka, kb = sum(ma.values()), sum(mb.values())
    n01, n10, nn, p = mcnemar(ma, mb)
    lo, hi = boot_delta(ma, mb)
    print(f"A={ka}/{nn}，B={kb}/{nn}，差 {100 * (kb - ka) / nn:+.1f}pp，"
          f"95% CI [{100 * lo:+.1f}, {100 * hi:+.1f}]，仅A过 {n01}，仅B过 {n10}，p={p:.4f}")


def classeval() -> None:
    ref = load(REF_CE)
    bad = sorted(i for i, v in ref.items() if not v)
    tags = [("基座", "base"), ("CPT", "cpt"), ("基座+A", "ab_a_base"),
            ("基座+B", "ab_b_base"), ("CPT+A", "ab_a_cpt"), ("CPT+B", "ab_b_cpt")]

    print("\n# ClassEval-Cangjie 82 题敏感性分析\n")
    print(f"参考解自检失败：{', '.join('id=' + b for b in bad)}\n")
    print("| 条件 | 84 题通过 | 82 题通过 |")
    print("|---|---|---|")
    d84, d82 = {}, {}
    for label, t in tags:
        r = load(RAW / f"cjbres_{t}_CE.jsonl")
        d84[t] = r
        d82[t] = {i: v for i, v in r.items() if i not in bad}
        print(f"| {label} | {sum(r.values())}/84 | {sum(d82[t].values())}/82 |")

    print("\n| 对照 | 题数 | A | B | 差 | 仅A过 | 仅B过 | McNemar p |")
    print("|---|---|---|---|---|---|---|---|")
    for label, a, b in (("基座", "ab_a_base", "ab_b_base"),
                        ("CPT", "ab_a_cpt", "ab_b_cpt")):
        for name, src, n in (("84 题", d84, 84), ("82 题", d82, 82)):
            A, B = src[a], src[b]
            ka, kb = sum(A.values()), sum(B.values())
            n01, n10, nn, p = mcnemar(A, B)
            print(f"| {label} | {name} | {ka} | {kb} | {100 * (kb - ka) / nn:+.1f}pp | "
                  f"{n01} | {n10} | {p:.4f} |")


def main() -> int:
    humaneval()
    classeval()
    return 0


if __name__ == "__main__":
    sys.exit(main())

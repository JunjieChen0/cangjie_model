#!/usr/bin/env python3
"""统一评分口径与敏感性分析（不重新生成，只读已存档的逐题记录）。

1. HumanEval：同一批 164 条输出按两种口径复评——原样 vs 剥离模型额外生成的顶层 main()。
   分种子报告 A/B 配对差值；合并两种子时按题聚类重抽样（每题同时取两个种子的结果）。
2. ClassEval：同样做原样/剥离两口径；保留 84 题，并剔除参考解自检失败的两题（id=12、35）重算。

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
CE_TAGS = [("基座", "base"), ("CPT", "cpt"), ("基座+A", "ab_a_base"),
           ("基座+B", "ab_b_base"), ("CPT+A", "ab_a_cpt"), ("CPT+B", "ab_b_cpt")]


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


def cluster_boot_delta(pairs: list[tuple[dict, dict]],
                       n: int = 10000, seed: int = 2026) -> tuple[float, float]:
    """两种子联合重抽样：一次抽题，同时带出两个种子在该题上的结果。"""
    ids = sorted(set(pairs[0][0]) & set(pairs[0][1]) & set(pairs[1][0]) & set(pairs[1][1]))
    rnd = random.Random(seed)
    d = []
    for _ in range(n):
        s = [rnd.choice(ids) for _ in ids]
        num = sum((b[i] - a[i]) for a, b in pairs for i in s)
        d.append(num / (2 * len(s)))
    d.sort()
    return d[int(0.025 * n)], d[int(0.975 * n)]


def pair_line(label: str, proto: str, a: dict[str, bool], b: dict[str, bool]) -> str:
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

    print("\n## A/B 配对差值（同一种子内，164 题）\n")
    print("| 种子 | 评分 | A | B | 差 | 差 95% CI | 仅A过 | 仅B过 | McNemar p |")
    print("|---|---|---|---|---|---|---|---|---|")
    for seed, a, b in (("seed42", "ab_a_cpt", "ab_b_cpt"),
                       ("seed7", "s7_a_cpt", "s7_b_cpt")):
        print(pair_line(seed, "原样", raw[a], raw[b]))
        print(pair_line(seed, "剥离", st[a], st[b]))

    print("\n## 两种子合并（328 题，剥离口径，按题聚类重抽样）\n")
    pairs = [(st["ab_a_cpt"], st["ab_b_cpt"]), (st["s7_a_cpt"], st["s7_b_cpt"])]
    ka = sum(sum(a.values()) for a, _ in pairs)
    kb = sum(sum(b.values()) for _, b in pairs)
    lo, hi = cluster_boot_delta(pairs)
    ma, mb = {}, {}
    for i, v in st["ab_a_cpt"].items():
        ma["42:" + i] = v
        mb["42:" + i] = st["ab_b_cpt"][i]
    for i, v in st["s7_a_cpt"].items():
        ma["7:" + i] = v
        mb["7:" + i] = st["s7_b_cpt"][i]
    n01, n10, nn, p = mcnemar(ma, mb)
    print(f"A={ka}/328，B={kb}/328，差 {100 * (kb - ka) / 328:+.1f}pp，"
          f"95% CI [{100 * lo:+.1f}, {100 * hi:+.1f}]（每题同时取两种子），"
          f"仅A过 {n01}，仅B过 {n10}，p={p:.4f}")


def classeval() -> None:
    ref = load(REF_CE)
    bad = sorted(i for i, v in ref.items() if not v)
    raw = {t: load(RAW / f"cjbres_{t}_CE.jsonl") for _, t in CE_TAGS}
    st = {t: load(STRIP / f"cjbres_stripped_{t}_CE.jsonl") for _, t in CE_TAGS}

    print("\n# ClassEval-Cangjie 两口径与 82 题敏感性\n")
    print(f"参考解自检失败：{', '.join('id=' + b for b in bad)}\n")
    print("| 条件 | 原样 84 题 | 剥离 84 题 | 原样 82 题 | 剥离 82 题 |")
    print("|---|---|---|---|---|")
    d84r, d84s, d82r, d82s = {}, {}, {}, {}
    for label, t in CE_TAGS:
        d84r[t] = raw[t]
        d84s[t] = st[t]
        d82r[t] = {i: v for i, v in raw[t].items() if i not in bad}
        d82s[t] = {i: v for i, v in st[t].items() if i not in bad}
        print(f"| {label} | {sum(d84r[t].values())} | {sum(d84s[t].values())} | "
              f"{sum(d82r[t].values())} | {sum(d82s[t].values())} |")

    print("\n| 对照 | 题数 | 评分 | A | B | 差 | 仅A过 | 仅B过 | McNemar p |")
    print("|---|---|---|---|---|---|---|---|---|")
    for label, a, b in (("基座", "ab_a_base", "ab_b_base"),
                        ("CPT", "ab_a_cpt", "ab_b_cpt")):
        for count, src in (("84 题", (d84r, d84s)), ("82 题", (d82r, d82s))):
            for proto, data in (("原样", src[0]), ("剥离", src[1])):
                A, B = data[a], data[b]
                ka, kb = sum(A.values()), sum(B.values())
                n01, n10, nn, p = mcnemar(A, B)
                print(f"| {label} | {count} | {proto} | {ka} | {kb} | "
                      f"{100 * (kb - ka) / nn:+.1f}pp | {n01} | {n10} | {p:.4f} |")

    n_main = {}
    for label, t in CE_TAGS:
        gens = [json.loads(l) for l in
                (RAW / f"cjb_{t}_CE.jsonl").open(encoding="utf-8") if l.strip()]
        n_main[t] = sum(1 for g in gens if "main(" in (g.get("generated_code") or ""))
    print("\n含 `main()` 的输出条数："
          + "，".join(f"{t}={n}/84" for t, n in n_main.items()))


def main() -> int:
    humaneval()
    classeval()
    return 0


if __name__ == "__main__":
    sys.exit(main())

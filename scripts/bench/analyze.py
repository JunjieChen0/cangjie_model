#!/usr/bin/env python3
"""最终结果分析：Pass@1 + Wilson 置信区间 + A/B 配对检验。

为什么必须给置信区间：每个条件只有 1 个随机种子，单点估计无法区分
「筛选方式的效应」与「训练随机性」。Wilson 区间让读者自己判断差异是否可信。

为什么用 McNemar：A/B 两组在同一批题上评测，属于配对设计；
普通比例检验会低估相关结构。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(".")
PREFIX = "cjbres"  # 干净重生成的结果用 cjbres2

MODELS = [
    ("基座 zero-shot", "base"),
    ("CPT zero-shot", "cpt"),
    ("基座 + A（编译筛选）", "ab_a_base"),
    ("基座 + B（行为筛选）", "ab_b_base"),
    ("CPT + A（编译筛选）", "ab_a_cpt"),
    ("CPT + B（行为筛选）", "ab_b_cpt"),
    ("基座 + SFT(旧数据)", "sftold"),
    ("CPT + SFT(旧数据)", "sftold_cpt"),
]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def load(p: Path) -> dict[str, bool]:
    out = {}
    if not p.exists():
        return out
    for line in p.open(encoding="utf-8"):
        if line.strip():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            out[str(r["id"])] = r.get("verdict") in ("pass", "pass_masked")
    return out


def cjb(p: Path) -> dict[str, bool]:
    return load(p)


def mcnemar(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, int, float]:
    ids = sorted(set(a) & set(b))
    n01 = sum(1 for i in ids if a[i] and not b[i])
    n10 = sum(1 for i in ids if b[i] and not a[i])
    k = n01 + n10
    if k == 0:
        return n01, n10, len(ids), 1.0
    p = min(1.0, 2 * sum(math.comb(k, i) for i in range(min(n01, n10) + 1)) / (2 ** k))
    return n01, n10, len(ids), p


def main() -> int:
    global PREFIX
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="cjbres",
                    help="cjbres=含格式污染的原始结果；cjbres2=禁止 main 后的干净结果")
    args = ap.parse_args()
    PREFIX = args.prefix
    print(f"# 仓颉特化模型 · 结果分析（来源前缀 `{PREFIX}`）\n")

    # ---------- 主表 ----------
    print("## 1. 各模型 × 各基准（Pass@1，括号为 95% Wilson 区间）\n")
    print("| 模型 | 文档集 62 | HumanEval 164 | ClassEval 84 |")
    print("|---|---|---|---|")
    rows = {}
    for label, tag in MODELS:
        d = load(ROOT / f"gen_{tag}.jsonl")
        h = cjb(ROOT / f"{PREFIX}_{tag}_HE.jsonl")
        c = cjb(ROOT / f"{PREFIX}_{tag}_CE.jsonl")
        rows[tag] = {"doc": d, "HE": h, "CE": c}
        def fmt(dd: dict, n: int) -> str:
            if not dd:
                return "未生成"
            k = sum(dd.values())
            lo, hi = wilson(k, n)
            return f"{100*k/n:.1f}% [{100*lo:.0f}–{100*hi:.0f}]"
        print(f"| {label} | {fmt(d, 62)} | {fmt(h, 164)} | {fmt(c, 84)} |")

    # ---------- A/B 配对检验 ----------
    print("\n## 2. A/B 配对检验（同一批题，McNemar 精确检验）\n")
    print("| 对照 | 基准 | A | B | 仅A过 | 仅B过 | p 值 | 判定 |")
    print("|---|---|---|---|---|---|---|---|")
    for pair, la, lb in [("基座", "ab_a_base", "ab_b_base"),
                         ("CPT", "ab_a_cpt", "ab_b_cpt")]:
        for bench, n in [("HE", 164), ("CE", 84), ("doc", 62)]:
            a, b = rows.get(la, {}).get(bench), rows.get(lb, {}).get(bench)
            if not a or not b:
                continue
            ka, kb = sum(a.values()), sum(b.values())
            n01, n10, nn, p = mcnemar(a, b)
            sig = "显著" if p < 0.05 else "不显著"
            print(f"| {pair} | {bench} | {100*ka/nn:.1f}% | {100*kb/nn:.1f}% | "
                  f"{n01} | {n10} | {p:.4f} | {sig} |")

    # ---------- 合并 HE+CE ----------
    print("\n## 3. 合并 HumanEval + ClassEval（248 题）\n")
    print("| 对照 | A | B | 差 | 仅A过 | 仅B过 | p 值 | 判定 |")
    print("|---|---|---|---|---|---|---|---|")
    for pair, la, lb in [("基座", "ab_a_base", "ab_b_base"),
                         ("CPT", "ab_a_cpt", "ab_b_cpt")]:
        merged = {}
        for tag in (la, lb):
            m = {}
            for bench in ("HE", "CE"):
                for k, v in rows.get(tag, {}).get(bench, {}).items():
                    m[f"{bench}:{k}"] = v
            merged[tag] = m
        a, b = merged[la], merged[lb]
        if not a or not b:
            continue
        nn = len(set(a) & set(b))
        ka, kb = sum(a.values()), sum(b.values())
        n01, n10, _, p = mcnemar(a, b)
        print(f"| {pair} | {100*ka/nn:.1f}% | {100*kb/nn:.1f}% | "
              f"{100*(kb-ka)/nn:+.1f}pp | {n01} | {n10} | {p:.4f} | "
              f"{'显著' if p < 0.05 else '不显著'} |")

    # ---------- 关键对照：SFT 是否伤害 CPT ----------
    print("\n## 4. SFT 对 CPT 基座的影响（同一基准，配对）\n")
    print("| 对照 | 基准 | CPT zero-shot | CPT+SFT | 差 | 仅CPT过 | 仅SFT过 | p 值 |")
    print("|---|---|---|---|---|---|---|---|")
    for tag, name in [("ab_a_cpt", "CPT+A"), ("ab_b_cpt", "CPT+B")]:
        for bench, n in [("HE", 164), ("CE", 84)]:
            base = rows.get("cpt", {}).get(bench)
            tgt = rows.get(tag, {}).get(bench)
            if not base or not tgt:
                continue
            kb, kt = sum(base.values()), sum(tgt.values())
            nn = len(set(base) & set(tgt))
            n01, n10, _, p = mcnemar(base, tgt)
            print(f"| CPT → {name} | {bench} | {100*kb/nn:.1f}% | {100*kt/nn:.1f}% | "
                  f"{100*(kt-kb)/nn:+.1f}pp | {n01} | {n10} | {p:.4f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())

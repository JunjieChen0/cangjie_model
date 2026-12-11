#!/usr/bin/env python3
"""Fn 对照的补充统计（导师第二轮意见 §4、P1-1）。事后补充，不属于 FORMAT_PLAN.md 的预设分析，结果只作描述。

  python scripts/bench/fn_stats_extra.py --dir results/fn > results/analysis/fn_stats_extra.md

内容：
1. 逐种子 × 配方的 Std / Fn 对照表（M1、原样、剥离），供论文附录直接引用。
2. Fn − Std 的跨种子 t 区间（每个种子先对 A、B 两个配方取平均，df = 4，与 A/B 的跨种子区间口径一致）。
3. 两个臂各自的协议效应 D_s = Δstrip − Δraw（B − A），平均绝对协议效应 MAE，
   以及 MAE_Std − MAE_Fn 的按题配对 bootstrap 区间（两个臂、五个种子共用同一组重抽题号）。
bootstrap：10,000 次，numpy 种子 2026。
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_fn import fn_cell  # noqa: E402
from seed_replication import N, SEEDS, cell, tag  # noqa: E402

B, SEED = 10000, 2026
PROMPTS = ("orig", "nomain")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def load_arms(d: Path, p: str) -> dict:
    """返回 {(arm, seed, g): cell}，arm ∈ {std, fn}。"""
    arms = {}
    for s in SEEDS:
        for g in "ab":
            std, fn = cell(tag(s, g, p)), fn_cell(d, s, g, p)
            if std is None or fn is None:
                sys.exit(f"{p} seed {s} {g}: 缺少单元")
            arms["std", s, g], arms["fn", s, g] = std, fn
    return arms


def per_pair_table(arms: dict) -> None:
    print("| 种子 | 配方 | Std M1 | Fn M1 | Std 原样 | Fn 原样 | Std 剥离 | Fn 剥离 | Fn−Std 原样 pp | Fn−Std 剥离 pp |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    tot = np.zeros(6, dtype=int)
    for s in SEEDS:
        for g in "ab":
            st, fn = arms["std", s, g], arms["fn", s, g]
            v = [st["main"], fn["main"], sum(st["raw"].values()), sum(fn["raw"].values()),
                 sum(st["st"].values()), sum(fn["st"].values())]
            tot += v
            print(f"| {s} | {g.upper()} | {v[0]} | {v[1]} | {v[2]} | {v[3]} | {v[4]} | {v[5]} | "
                  f"{100 * (v[3] - v[2]) / N:+.1f} | {100 * (v[5] - v[4]) / N:+.1f} |")
    n = 2 * len(SEEDS) * N
    print(f"| 合计 | — | {tot[0]} | {tot[1]} | {tot[2]} | {tot[3]} | {tot[4]} | {tot[5]} | "
          f"{100 * (tot[3] - tot[2]) / n:+.1f} | {100 * (tot[5] - tot[4]) / n:+.1f} |")


def cross_seed(arms: dict) -> None:
    tq = stats.t.ppf(0.975, len(SEEDS) - 1)
    print("\n跨种子描述性区间（每个种子取 A、B 两个配方的平均 Fn − Std，df = 4，探索性）：\n")
    print("| 口径 | 逐种子 Fn − Std（pp，种子 42/7/1/2/3） | 均值 | SD | 95% t 区间 |\n|---|---|---|---|---|")
    for proto, name in (("raw", "原样"), ("st", "剥离")):
        v = np.array([np.mean([100 * (sum(arms["fn", s, g][proto].values()) - sum(arms["std", s, g][proto].values())) / N
                               for g in "ab"]) for s in SEEDS])
        sd = v.std(ddof=1)
        h = tq * sd / np.sqrt(len(v))
        print(f"| {name} | {' / '.join(f'{x:+.2f}' for x in v)} | {v.mean():+.2f} | {sd:.2f} | "
              f"[{v.mean() - h:+.2f}, {v.mean() + h:+.2f}] |")


def effects(arms: dict, arm: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """返回 (逐种子 D_s, 逐题 B−A 差值矩阵 raw, st)，矩阵形状为 (种子, 题)。"""
    ids = sorted(arms[arm, SEEDS[0], "a"]["raw"], key=lambda x: (len(x), x))
    m = {(g, proto): np.array([[arms[arm, s, g][proto][i] for i in ids] for s in SEEDS], dtype=float)
         for g in "ab" for proto in ("raw", "st")}
    dr, ds = m["b", "raw"] - m["a", "raw"], m["b", "st"] - m["a", "st"]
    return ds.mean(1) - dr.mean(1), dr, ds


def protocol_compare(arms: dict) -> None:
    idx = np.random.default_rng(SEED).integers(0, N, size=(B, N))
    D, bm = {}, {}
    for arm in ("std", "fn"):
        D[arm], dr, ds = effects(arms, arm)
        bm[arm] = 100 * np.abs(ds[:, idx].mean(2) - dr[:, idx].mean(2)).mean(0)  # 每次重抽的 MAE
    print("\n| 种子 | D_s Std（pp） | D_s Fn（pp） | \\|D_s\\| Std − \\|D_s\\| Fn |\n|---|---|---|---|")
    for k, s in enumerate(SEEDS):
        a, b = 100 * D["std"][k], 100 * D["fn"][k]
        print(f"| {s} | {a:+.2f} | {b:+.2f} | {abs(a) - abs(b):+.2f} |")
    mae = {a: 100 * np.abs(D[a]).mean() for a in D}
    diff = bm["std"] - bm["fn"]
    lo, hi = np.percentile(diff, [2.5, 97.5])
    print(f"\n- 有符号均值：Std {100 * D['std'].mean():+.2f} pp，Fn {100 * D['fn'].mean():+.2f} pp。")
    for a, name in (("std", "Std"), ("fn", "Fn")):
        l, h = np.percentile(bm[a], [2.5, 97.5])
        print(f"- MAE {name} = {mae[a]:.2f} pp（按题 bootstrap 95% [{l:.2f}, {h:.2f}]）")
    print(f"- MAE_Std − MAE_Fn = {mae['std'] - mae['fn']:+.2f} pp，配对 bootstrap 95% [{lo:+.2f}, {hi:+.2f}]，"
          f"P(差值 ≤ 0) = {(diff <= 0).mean():.3f}")
    print("- 说明：MAE 是绝对值的平均，在题目重抽样下有向上偏倚，区间只作描述；只有 5 个种子，不作显著性判断。")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    d = Path(ap.parse_args().dir)
    print("# Fn 对照的补充统计（事后，描述性）\n")
    print("由 `scripts/bench/fn_stats_extra.py` 生成，响应导师第二轮意见 §4 与 P1-1；不属于 `FORMAT_PLAN.md` 的预设判定。"
          "Std 为存档的同种子、同配方、同提示 adapter；Fn 为 `results/fn/`。计数为 164 题中的通过数。")
    for p in PROMPTS:
        arms = load_arms(d, p)
        print(f"\n## 提示 {p}\n\n### 逐种子 × 配方\n")
        per_pair_table(arms)
        cross_seed(arms)
        print("\n### 协议效应：Std 与 Fn 对比（B − A）")
        protocol_compare(arms)
    return 0


if __name__ == "__main__":
    sys.exit(main())

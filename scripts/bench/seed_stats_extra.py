#!/usr/bin/env python3
"""五种子 A/B 的补充统计（导师意见 §6）。事后补充，不属于 SEEDS_PLAN.md 的预设分析，结果标为敏感性分析。

  python scripts/bench/seed_stats_extra.py > results/analysis/seed_stats_extra.md

内容：每个种子的协议效应 D_s = Δstrip − Δraw 及按题配对 bootstrap 区间；有符号均值与平均绝对协议效应（MAE）；
跨种子 t 区间（探索性）；逐种子 McNemar 的 Holm 校正；原 M3 与对称 M3-sym 及其组成；先导种子（42、7）与新增种子（1、2、3）分开。
bootstrap：10,000 次，numpy 种子 2026，每次重抽 164 个题号，所有种子共用同一组题号。
"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile import mcnemar  # noqa: E402
from seed_replication import N, PROMPTS, SEEDS, cell, sign, tag  # noqa: E402

B, SEED, ALPHA = 10000, 2026, 0.05
PILOT, NEW = (42, 7), (1, 2, 3)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        adj[i] = run
    return adj


def pct(x: float) -> str:
    return f"{100 * x:+.2f}"


def ci(v: np.ndarray) -> str:
    lo, hi = np.percentile(v, [2.5, 97.5])
    return f"[{pct(lo)}, {pct(hi)}]"


def load_prompt(p: str) -> tuple[dict, dict]:
    cells = {(s, g): cell(tag(s, g, p)) for s in SEEDS for g in "ab"}
    if any(v is None for v in cells.values()):
        sys.exit(f"{p}: 缺少单元")
    ids = sorted(set.intersection(*(set(c["raw"]) for c in cells.values())), key=lambda s: (len(s), s))
    m = {(g, proto): np.array([[cells[(s, g)][proto][i] for i in ids] for s in SEEDS], dtype=float)
         for g in "ab" for proto in ("raw", "st")}
    return cells, m


def protocol_effects(p: str, m: dict) -> tuple[np.ndarray, np.ndarray]:
    diff_raw, diff_st = m["b", "raw"] - m["a", "raw"], m["b", "st"] - m["a", "st"]
    dr, ds = diff_raw.mean(1), diff_st.mean(1)
    D = ds - dr
    idx = np.random.default_rng(SEED).integers(0, diff_raw.shape[1], size=(B, diff_raw.shape[1]))
    bD = diff_st[:, idx].mean(2) - diff_raw[:, idx].mean(2)  # (种子, B)
    print(f"\n## {p} 提示\n")
    print("### 协议效应 D_s = Δstrip − Δraw（pp，B−A）\n")
    print("| 种子 | 组 | Δraw | Δstrip | D_s [95% 配对 bootstrap] |")
    print("|---|---|---|---|---|")
    for k, s in enumerate(SEEDS):
        grp = "先导" if s in PILOT else "新增"
        print(f"| {s} | {grp} | {pct(dr[k])} | {pct(ds[k])} | {pct(D[k])} {ci(bD[k])} |")
    print(f"\n- 有符号平均协议效应：{pct(D.mean())} pp {ci(bD.mean(0))}")
    print(f"- 平均绝对协议效应 MAE：{pct(np.abs(D).mean())} pp {ci(np.abs(bD).mean(0))}"
          "（绝对值的 bootstrap 分布偏向正值，区间仅作描述）")
    for name, grp in (("先导 42、7", PILOT), ("新增 1、2、3", NEW)):
        k = [SEEDS.index(s) for s in grp]
        print(f"- {name}：平均 D {pct(D[k].mean())} pp，MAE {pct(np.abs(D[k]).mean())} pp")
    return dr, ds


def cross_seed(dr: np.ndarray, ds: np.ndarray) -> None:
    print("\n### 跨种子 t 区间（探索性，df=4；固定题目，近似训练种子变异）\n")
    print("| 口径 | 五种子平均 B−A | 种子间 SD | t 型 95% 区间 | 先导平均 | 新增平均 |")
    print("|---|---|---|---|---|---|")
    tq = stats.t.ppf(0.975, len(SEEDS) - 1)
    for name, v in (("原样", dr), ("剥离", ds)):
        sd = v.std(ddof=1)
        h = tq * sd / np.sqrt(len(v))
        pil = v[[SEEDS.index(s) for s in PILOT]].mean()
        new = v[[SEEDS.index(s) for s in NEW]].mean()
        print(f"| {name} | {pct(v.mean())} | {100 * sd:.2f} | [{pct(v.mean() - h)}, {pct(v.mean() + h)}] | "
              f"{pct(pil)} | {pct(new)} |")


def decisions(cells: dict, dr: np.ndarray, ds: np.ndarray) -> None:
    print("\n### 逐种子检验、Holm 校正与 M3\n")
    pr = [mcnemar(cells[(s, "a")]["raw"], cells[(s, "b")]["raw"])[3] for s in SEEDS]
    ps = [mcnemar(cells[(s, "a")]["st"], cells[(s, "b")]["st"])[3] for s in SEEDS]
    hr, hs = holm(pr), holm(ps)
    print("| 种子 | p 原样（Holm） | p 剥离（Holm） | 严格反转 | 平局变化 | 显著性获得 | 显著性丢失 | 原 M3 | M3-sym | M3-sym（Holm） |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    yn = {True: "是", False: "否"}
    tot = dict.fromkeys(("F", "T", "gain", "lose", "m3", "sym", "symh"), 0)
    for k, s in enumerate(SEEDS):
        a, b = sign(round(dr[k] * N)), sign(round(ds[k] * N))
        sr, ss = pr[k] < ALPHA, ps[k] < ALPHA
        row = {"F": a * b < 0, "T": (a == 0) != (b == 0), "gain": (not sr) and ss, "lose": sr and not ss,
               "m3": a != b or (sr and not ss), "sym": a != b or sr != ss,
               "symh": a != b or (hr[k] < ALPHA) != (hs[k] < ALPHA)}
        for key, val in row.items():
            tot[key] += val
        print(f"| {s} | {pr[k]:.4f}（{hr[k]:.4f}） | {ps[k]:.4f}（{hs[k]:.4f}） | "
              + " | ".join(yn[row[x]] for x in ("F", "T", "gain", "lose", "m3", "sym", "symh")) + " |")
    print(f"\n合计：严格反转 {tot['F']}，平局变化 {tot['T']}，显著性获得 {tot['gain']}，显著性丢失 {tot['lose']}，"
          f"原 M3 {tot['m3']}/5，M3-sym {tot['sym']}/5，M3-sym（Holm）{tot['symh']}/5。")


def main() -> int:
    print("# 五种子 A/B 补充统计（敏感性分析，非预设）\n")
    print("由 `scripts/bench/seed_stats_extra.py` 生成。原 M3 定义见 `SEEDS_PLAN.md`，此处保留不变；"
          "M3-sym = 符号改变，或原样与剥离的名义显著性（p<0.05）不同。")
    print("Holm 校正在每个提示 × 口径内对 5 个种子的 McNemar p 进行。先导种子 42、7 与后续种子 1、2、3 分开列出，"
          "后者不是独立的外部验证。")
    for p in PROMPTS:
        cells, m = load_prompt(p)
        dr, ds = protocol_effects(p, m)
        cross_seed(dr, ds)
        decisions(cells, dr, ds)
    return 0


if __name__ == "__main__":
    sys.exit(main())

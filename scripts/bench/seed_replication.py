#!/usr/bin/env python3
"""多种子 × 双 prompt 复现实验的分析（口径见 SEEDS_PLAN.md，先于数据写定）。

只读已存档的生成与逐题判定，不重新评测。缺文件的单元跳过并在输出中注明。

用法（仓库根目录）：
    python scripts/bench/seed_replication.py > results/analysis/seed_replication.md
    python scripts/bench/seed_replication.py --check-legacy   # 复算已报告的两种子合并区间
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile import boot_delta, load, mcnemar  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAW = Path("results/cangjiebench")
STRIP = Path("results/stripped")
MAIN = re.compile(r"\bmain\s*\(")   # 与 diag_main.py 相同
N = 164
SEEDS = [42, 7, 1, 2, 3]
PROMPTS = ["orig", "nomain"]
BIG = 33        # 「大规模出现」：M1 ≥ 20%
AVOID = 0.10    # 「可规避」：M1 < 10%


def tag(seed: int, g: str, p: str) -> str:
    """存档命名：seed42×orig 与 seed7×nomain 沿用旧名，其余带 prompt 标记。"""
    if seed == 42:
        return f"ab_{g}_cpt" if p == "orig" else f"ab_{g}_cpt_nm"
    if seed == 7:
        return f"s7_{g}_cpt" if p == "nomain" else f"s7_{g}_cpt_orig"
    return f"sd{seed}_{g}_cpt_{'nm' if p == 'nomain' else 'orig'}"


def ref_tag(model: str, p: str) -> str:
    return model if p == "orig" else f"{model}_nm"


def cell(t: str) -> dict | None:
    g, r, s = (RAW / f"cjb_{t}_HE.jsonl", RAW / f"cjbres_{t}_HE.jsonl",
               STRIP / f"cjbres_stripped_{t}_HE.jsonl")
    if not (g.exists() and r.exists() and s.exists()):
        return None
    gens = [json.loads(l) for l in g.open(encoding="utf-8") if l.strip()]
    raw, st = load(r), load(s)
    if len(raw) != N or len(st) != N:
        sys.exit(f"{t}: 题数不是 {N}")
    return {"main": sum(bool(MAIN.search(x.get("generated_code") or "")) for x in gens),
            "raw": raw, "st": st,
            "rescued": sum(1 for i in raw if not raw[i] and st[i])}


def sign(x: int) -> int:
    return (x > 0) - (x < 0)


def cluster_boot(pairs: list[tuple[dict, dict]], n: int = 10000, seed: int = 2026) -> tuple[float, float]:
    """按题聚类重抽样：一次抽题，同时带出全部种子在该题上的 A/B 结果。K=2 时与 reconcile.py 一致。"""
    ids = sorted(set.intersection(*(set(a) & set(b) for a, b in pairs)))
    rnd = random.Random(seed)
    d = []
    for _ in range(n):
        s = [rnd.choice(ids) for _ in ids]
        d.append(sum(b[i] - a[i] for a, b in pairs for i in s) / (len(pairs) * len(s)))
    d.sort()
    return d[int(0.025 * n)], d[int(0.975 * n)]


def stacked_mcnemar(pairs: list[tuple[dict, dict]]) -> tuple[int, int, float]:
    ma, mb = {}, {}
    for k, (a, b) in enumerate(pairs):
        for i in a:
            ma[f"{k}:{i}"], mb[f"{k}:{i}"] = a[i], b[i]
    n01, n10, _, p = mcnemar(ma, mb)
    return n01, n10, p


def pp(x: float) -> str:
    return f"{100 * x:+.1f}"


def ab_unit(a: dict, b: dict) -> dict:
    out = {}
    for proto in ("raw", "st"):
        ka, kb = sum(a[proto].values()), sum(b[proto].values())
        _, _, _, p = mcnemar(a[proto], b[proto])
        lo, hi = boot_delta(a[proto], b[proto])
        out[proto] = (ka, kb, (kb - ka) / N, lo, hi, p)
    dr, ds = out["raw"][1] - out["raw"][0], out["st"][1] - out["st"][0]
    out["M3"] = sign(dr) != sign(ds) or (out["raw"][5] < 0.05 <= out["st"][5])
    return out


def report() -> None:
    cells = {(s, g, p): cell(tag(s, g, p)) for s in SEEDS for g in "ab" for p in PROMPTS}
    refs = {(m, p): cell(ref_tag(m, p)) for m in ("base", "cpt") for p in PROMPTS}
    missing = [tag(*k) for k, v in cells.items() if v is None] + \
              [ref_tag(*k) for k, v in refs.items() if v is None]

    print("# 多种子 × 双 prompt 复现实验（HumanEval-Cangjie 164 题，CPT+SFT）\n")
    print("口径与判定规则见 `SEEDS_PLAN.md`（先于数据写定）。"
          "M1 = 含 `main()` 条数，M2 = 原样失败、剥离通过的题数。\n")
    if missing:
        print(f"> 缺少单元：{', '.join(missing)}\n")

    print("## 1. 逐单元结果\n")
    print("| 种子 | prompt | M1 A / B | 原样 A / B | 剥离 A / B | M2 A / B | "
          "原样 B−A（p） | 剥离 B−A [95% CI]（p） | M3 |")
    print("|---|---|---|---|---|---|---|---|---|")
    units = {}
    for p in PROMPTS:
        for s in SEEDS:
            a, b = cells[(s, "a", p)], cells[(s, "b", p)]
            if a is None or b is None:
                continue
            u = units[(s, p)] = ab_unit(a, b)
            r, t = u["raw"], u["st"]
            print(f"| {s} | {p} | {a['main']} / {b['main']} | {r[0]} / {r[1]} | {t[0]} / {t[1]} | "
                  f"{a['rescued']} / {b['rescued']} | {pp(r[2])}pp（{r[5]:.4f}） | "
                  f"{pp(t[2])}pp [{pp(t[3])}, {pp(t[4])}]（{t[5]:.4f}） | {'是' if u['M3'] else '否'} |")

    print("\n参照（zero-shot）：")
    for m in ("base", "cpt"):
        for p in PROMPTS:
            c = refs[(m, p)]
            if c:
                print(f"- {m} × {p}：M1={c['main']}，原样 {sum(c['raw'].values())}，"
                      f"剥离 {sum(c['st'].values())}")

    print("\n## 2. RQ2 判定\n")
    orig = [s for s in SEEDS if (s, "orig") in units]
    k = sum(units[(s, "orig")]["M3"] for s in orig)
    big = [(s, g) for s in orig for g in "ab" if cells[(s, g, "orig")]["main"] >= BIG]
    print(f"- orig prompt：M3 成立 {k}/{len(orig)} 个种子"
          f"（{', '.join(str(s) for s in orig if units[(s, 'orig')]['M3']) or '无'}）。")
    print(f"- orig prompt：M1 ≥ {BIG}（20%）的组："
          f"{', '.join(f'seed{s}-{g.upper()}' for s, g in big) or '无'}。")
    nm = [s for s in SEEDS if (s, "nomain") in units]
    fail = [(s, g) for s in nm for g in "ab" if cells[(s, g, "nomain")]["main"] >= AVOID * N]
    m3n = [s for s in nm if units[(s, "nomain")]["M3"]]
    print(f"- nomain prompt：{2 * len(nm)} 个 SFT 单元中 M1 ≥ 10% 的有 {len(fail)} 个"
          f"（{', '.join(f'seed{s}-{g.upper()}' for s, g in fail) or '无'}），"
          f"M3 成立 {len(m3n)} 个种子（{', '.join(map(str, m3n)) or '无'}）。")

    print("\n## 3. prompt 效应（同一适配器配对）\n")
    print("| 适配器 | M1 orig → nomain | 剥离通过 orig → nomain | 差（McNemar p） |")
    print("|---|---|---|---|")
    rows = [(f"seed{s}-{g.upper()}", cells[(s, g, "orig")], cells[(s, g, "nomain")])
            for s in SEEDS for g in "ab"] + \
           [(m, refs[(m, "orig")], refs[(m, "nomain")]) for m in ("cpt", "base")]
    for name, o, n in rows:
        if o is None or n is None:
            continue
        ko, kn = sum(o["st"].values()), sum(n["st"].values())
        _, _, _, p = mcnemar(o["st"], n["st"])
        print(f"| {name} | {o['main']} → {n['main']} | {ko} → {kn} | {pp((kn - ko) / N)}pp（{p:.4f}） |")

    # 附加（预注册之外）：10 个 SFT 适配器合并的 nomain − orig，按题聚类
    sft_keys = [(s, g) for s in SEEDS for g in "ab"
                if cells[(s, g, "orig")] and cells[(s, g, "nomain")]]
    for proto, name in (("raw", "原样"), ("st", "剥离")):
        pairs = [(cells[(s, g, "orig")][proto], cells[(s, g, "nomain")][proto]) for s, g in sft_keys]
        d = sum(n[i] - o[i] for o, n in pairs for i in o) / (N * len(pairs))
        lo, hi = cluster_boot(pairs)
        print(f"\n- 附加：{len(pairs)} 个 SFT 适配器合并 nomain − orig（{name}）："
              f"{pp(d)}pp，按题聚类 95% CI [{pp(lo)}, {pp(hi)}]", end="")
    print()

    print("\n## 4. RQ3：A/B 合并（剥离口径，按题聚类重抽样）\n")
    print("| prompt | 种子 | A | B | B−A | 95% CI | 仅A过 | 仅B过 | McNemar p | B>A 的种子 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for p in PROMPTS:
        ss = [s for s in SEEDS if (s, p) in units]
        if not ss:
            continue
        pairs = [(cells[(s, "a", p)]["st"], cells[(s, "b", p)]["st"]) for s in ss]
        ka = sum(sum(a.values()) for a, _ in pairs)
        kb = sum(sum(b.values()) for _, b in pairs)
        lo, hi = cluster_boot(pairs)
        n01, n10, pv = stacked_mcnemar(pairs)
        win = sum(sum(b.values()) > sum(a.values()) for a, b in pairs)
        tot = N * len(ss)
        print(f"| {p} | {','.join(map(str, ss))} | {ka}/{tot} | {kb}/{tot} | {pp((kb - ka) / tot)}pp | "
              f"[{pp(lo)}, {pp(hi)}] | {n01} | {n10} | {pv:.4f} | {win}/{len(ss)} |")

    # 附加（预注册之外）：逐次去掉一个种子后的合并 B−A（描述性）
    for p in PROMPTS:
        ss = [s for s in SEEDS if (s, p) in units]
        if len(ss) < 2:
            continue
        loo = []
        for drop in ss:
            rest = [s for s in ss if s != drop]
            d = sum(sum(cells[(s, "b", p)]["st"].values()) - sum(cells[(s, "a", p)]["st"].values())
                    for s in rest) / (N * len(rest))
            loo.append(f"去 {drop}：{pp(d)}")
        print(f"\n- 附加：{p} 留一种子 B−A（pp）：{'；'.join(loo)}", end="")
    print()

    print("\n## 5. RQ1：SFT 相对 CPT zero-shot（剥离口径）\n")
    for p in PROMPTS:
        c = refs[("cpt", p)]
        if c is None:
            continue
        kc = sum(c["st"].values())
        sft = [(s, g, sum(cells[(s, g, p)]["st"].values()))
               for s in SEEDS for g in "ab" if cells[(s, g, p)]]
        if not sft:
            continue
        below = sum(k < kc for _, _, k in sft)
        mean = sum(k for *_, k in sft) / len(sft)
        # 附加（预注册之外）：SFT−CPT 合并差的按题聚类 95% CI
        lo, hi = cluster_boot([(c["st"], cells[(s, g, p)]["st"]) for s, g, _ in sft])
        print(f"- {p}：CPT {kc}/164；{len(sft)} 个 SFT 单元中 {below} 个低于 CPT，"
              f"平均 {mean:.1f}/164（{pp((mean - kc) / N)}pp，附加 95% CI [{pp(lo)}, {pp(hi)}]）。")


def check_legacy() -> None:
    """复算 REPORT 已报告的两种子合并：seed42×orig 与 seed7×nomain（当时未区分 prompt）。"""
    pairs = []
    for s, p in ((42, "orig"), (7, "nomain")):
        pairs.append((load(STRIP / f"cjbres_stripped_{tag(s, 'a', p)}_HE.jsonl"),
                      load(STRIP / f"cjbres_stripped_{tag(s, 'b', p)}_HE.jsonl")))
    lo, hi = cluster_boot(pairs)
    n01, n10, pv = stacked_mcnemar(pairs)
    print(f"legacy 合并：CI [{pp(lo)}, {pp(hi)}]，仅A过 {n01}，仅B过 {n10}，p={pv:.4f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-legacy", action="store_true")
    args = ap.parse_args()
    check_legacy() if args.check_legacy else report()

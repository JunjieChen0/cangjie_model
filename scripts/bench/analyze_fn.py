#!/usr/bin/env python3
"""训练格式对照分析（FORMAT_PLAN.md §5–§6，结果出来前写定）。

  python scripts/bench/analyze_fn.py --dir results/fn > results/analysis/fn.md

Fn：results/fn/ 下 cjb_pub_fn<seed>_<g>_cpt_<orig|nm>_HE.jsonl（生成）、res_pub_<…>_HE.jsonl（原样）、
    res_pub_<…>_strip_HE.jsonl（剥离），由 eval_pub1a.sh 在统一环境评分。
Std：存档的同种子、同配方、同提示 adapter（seed_replication.cell）。CPT 参照：存档 cpt（orig）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile import load, mcnemar  # noqa: E402
from seed_replication import N, SEEDS, cell, cluster_boot, sign, tag  # noqa: E402

MAIN = re.compile(r"\bmain\s*\(")
RUNTASK = re.compile(r"\brunTask\b")
ALPHA = 0.05

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        adj[i] = run
    return adj


def pp(x: float) -> str:
    return f"{100 * x:+.1f}"


def yn(x: bool) -> str:
    return "是" if x else "否"


def fn_cell(d: Path, s: int, g: str, p: str) -> dict | None:
    t = f"fn{s}_{g}_cpt_{'orig' if p == 'orig' else 'nm'}"
    gen, r, st = d / f"cjb_pub_{t}_HE.jsonl", d / f"res_pub_{t}_HE.jsonl", d / f"res_pub_{t}_strip_HE.jsonl"
    if not (gen.exists() and r.exists() and st.exists()):
        return None
    codes = [json.loads(l).get("generated_code") or "" for l in gen.open(encoding="utf-8") if l.strip()]
    raw, strip = load(r), load(st)
    if len(raw) != N or len(strip) != N:
        sys.exit(f"{t}: 题数不是 {N}")
    return {"main": sum(bool(MAIN.search(c)) for c in codes), "runtask": sum(bool(RUNTASK.search(c)) for c in codes),
            "raw": raw, "st": strip}


def pairs_for(d: Path, p: str) -> list[tuple]:
    out = []
    for s in SEEDS:
        for g in "ab":
            f, std = fn_cell(d, s, g, p), cell(tag(s, g, p))
            if f and std:
                out.append((s, g, std, f))
    return out


def entry_section(pr: list[tuple]) -> bool:
    print("### P1 额外入口（M1）\n\n| 种子 | 配方 | Std M1 | Fn M1 | Fn 含 runTask |\n|---|---|---|---|---|")
    down = 0
    for s, g, std, f in pr:
        down += f["main"] < std["main"]
        print(f"| {s} | {g.upper()} | {std['main']} | {f['main']} | {f['runtask']} |")
    ts, tf = sum(x[2]["main"] for x in pr), sum(x[3]["main"] for x in pr)
    dropped = tf <= ts / 2 and down >= 8
    print(f"\n合计 Std {ts} → Fn {tf}（{len(pr) * N} 条输出）；下降的配对 {down}/{len(pr)}。"
          f"判据「合计至少减半且至少 8 对下降」：{'满足' if dropped else '不满足'}。")
    return dropped


def pass_section(pr: list[tuple], proto: str, label: str) -> str:
    print(f"\n### {label}：Fn − Std\n\n| 种子 | 配方 | Std | Fn | 差（pp） | McNemar p | Holm |\n|---|---|---|---|---|---|---|")
    ps = [mcnemar(std[proto], f[proto])[3] for _, _, std, f in pr]
    for (s, g, std, f), p, h in zip(pr, ps, holm(ps)):
        a, b = sum(std[proto].values()), sum(f[proto].values())
        print(f"| {s} | {g.upper()} | {a} | {b} | {pp((b - a) / N)} | {p:.4f} | {h:.4f} |")
    pairs = [(std[proto], f[proto]) for _, _, std, f in pr]
    mean = sum(sum(f.values()) - sum(a.values()) for a, f in pairs) / (len(pairs) * N)
    lo, hi = cluster_boot(pairs)
    verdict = "上升" if lo > 0 else "下降" if hi < 0 else "无可分辨变化"
    print(f"\n合并 {len(pairs)} 对平均差 {pp(mean)} pp，按题聚类 95% CI [{pp(lo)}, {pp(hi)}] → {verdict}。")
    return verdict


def cpt_section(pr: list[tuple]) -> bool:
    cpt = cell("cpt")
    pairs = [(cpt["st"], f["st"]) for _, _, _, f in pr]
    mean = sum(sum(f.values()) - sum(c.values()) for c, f in pairs) / (len(pairs) * N)
    lo, hi = cluster_boot(pairs)
    fn_mean = sum(sum(f["st"].values()) for *_, f in pr) / len(pr)
    print(f"\n### P4 相对 CPT（剥离）\n\nFn 平均 {fn_mean:.1f}/164 vs CPT {sum(cpt['st'].values())}/164；"
          f"差 {pp(mean)} pp，95% CI [{pp(lo)}, {pp(hi)}] → {'仍低于 CPT' if hi < 0 else '不能判定低于 CPT'}。")
    return hi < 0


def ab_row(ca: dict, cb: dict) -> tuple:
    kr = sum(cb["raw"].values()) - sum(ca["raw"].values())
    ks = sum(cb["st"].values()) - sum(ca["st"].values())
    pr_, ps_ = mcnemar(ca["raw"], cb["raw"])[3], mcnemar(ca["st"], cb["st"])[3]
    F = sign(kr) * sign(ks) < 0
    m3 = sign(kr) != sign(ks) or (pr_ < ALPHA <= ps_)
    sym = sign(kr) != sign(ks) or ((pr_ < ALPHA) != (ps_ < ALPHA))
    return kr, ks, pr_, ps_, F, m3, sym


def ab_section(d: Path, p: str) -> None:
    print(f"\n### P5 排名敏感性（{p}）：每个种子的 B−A\n")
    print("| 种子 | 条件 | Δraw（p） | Δstrip（p） | 严格反转 | 原 M3 | M3-sym |\n|---|---|---|---|---|---|---|")
    tot = {"Std": [0, 0, 0], "Fn": [0, 0, 0]}
    for s in SEEDS:
        for cond, ca, cb in (("Std", cell(tag(s, "a", p)), cell(tag(s, "b", p))),
                             ("Fn", fn_cell(d, s, "a", p), fn_cell(d, s, "b", p))):
            if not (ca and cb):
                continue
            kr, ks, pr_, ps_, F, m3, sym = ab_row(ca, cb)
            for k, v in enumerate((F, m3, sym)):
                tot[cond][k] += v
            print(f"| {s} | {cond} | {pp(kr / N)}（{pr_:.4f}） | {pp(ks / N)}（{ps_:.4f}） | {yn(F)} | {yn(m3)} | {yn(sym)} |")
    for cond, (F, m3, sym) in tot.items():
        print(f"\n- {cond}：严格反转 {F}，原 M3 {m3}，M3-sym {sym}")


def seed_direction(pr: list[tuple]) -> bool:
    diffs = [(sum(f["st"].values()) - sum(std["st"].values())) for _, _, std, f in pr]
    mixed = any(x > 0 for x in diffs) and any(x < 0 for x in diffs)
    print(f"\n### 各配对 Fn−Std（剥离）方向\n\n正 {sum(x > 0 for x in diffs)}、负 {sum(x < 0 for x in diffs)}、"
          f"零 {sum(x == 0 for x in diffs)} → {'方向不一致' if mixed else '方向一致'}。")
    return mixed


def interpret(dropped: bool, raw_v: str, st_v: str, below: bool, mixed: bool) -> None:
    print("\n## 按 FORMAT_PLAN §6 的解释（多行可同时成立）\n")
    lines = []
    if dropped and raw_v == "上升" and st_v == "无可分辨变化":
        lines.append("入口冲突下降，原样上升，剥离无可分辨变化 → 训练格式主要影响输出契约兼容性")
    if dropped and raw_v == "上升" and st_v == "上升":
        lines.append("入口冲突下降，原样与剥离都上升 → 格式调整可能同时改善接口兼容性与下游功能表现")
    if dropped and below:
        lines.append("入口冲突下降，但剥离仍低于 CPT → 入口格式只能解释部分 SFT 退化")
    if not dropped:
        lines.append("入口冲突没有下降 → 声明入口的训练格式可能不是主要因素，或改名干预不足")
    if mixed:
        lines.append("各种子 Fn−Std 方向不一致 → 格式干预的作用受训练随机性影响")
    if not lines:
        lines.append("没有命中 §6 预设的任何一行；按各指标如实描述")
    for x in lines:
        print(f"- {x}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    d = Path(ap.parse_args().dir)
    print("# 训练格式对照结果（Function-only vs Standalone SFT）\n")
    print("由 `scripts/bench/analyze_fn.py` 生成，指标与解释规则见 `FORMAT_PLAN.md`（训练前冻结）。"
          "区间为按题聚类 bootstrap（10,000 次，种子 2026）。\n")
    for p in ("orig", "nomain"):
        pr = pairs_for(d, p)
        print(f"## {p} 提示（{len(pr)} 对）\n")
        if not pr:
            print("尚无完整配对。\n")
            continue
        dropped = entry_section(pr)
        raw_v = pass_section(pr, "raw", "P2 原样 Pass@1")
        st_v = pass_section(pr, "st", "P3 剥离 Pass@1")
        below = cpt_section(pr) if p == "orig" else False
        mixed = seed_direction(pr)
        ab_section(d, p)
        if p == "orig":
            interpret(dropped, raw_v, st_v, below, mixed)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

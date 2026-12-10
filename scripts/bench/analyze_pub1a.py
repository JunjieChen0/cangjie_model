#!/usr/bin/env python3
"""实验 1a 分析（口径见 MODELS_PLAN.md §4、§5，先于正式结果写定）。

只读评测产出，不重新评测。每个模型需要（--dir 下）：
  cjb_pub_<tag>_HE.jsonl         生成记录（截断数、token 用量）
  res_pub_<tag>_HE.jsonl         原样口径逐题判定
  res_pub_<tag>_strip_HE.jsonl   剥离口径逐题判定（同一评测器、同一环境）
  count_pub_<tag>.json           strip_main_1a.py count 的入口计数

用法（仓库根目录）：
  python scripts/bench/analyze_pub1a.py --dir results/pub1a > results/analysis/pub1a.md
  python scripts/bench/analyze_pub1a.py --dir results/pub1a/smoke --n 10 --no-ref   # 冒烟跑通用
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile import boot_delta, load, mcnemar  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 主分析：9 个 API 模型（§2）
MAIN = [("gpt-6.2-astra", "astra"), ("gpt-6-luna", "luna"),
        ("doubao-seed-2.1-pro", "doubao21pro"), ("doubao-seed-2.1-lite", "doubao21lite"),
        ("deepseek-v4-pro", "dsv4pro"), ("deepseek-v4-flash", "dsv4flash"),
        ("glm-5.4", "glm54"), ("glm-5.3-flash", "glm53flash"), ("kimi-k3.1-pro", "kimik31pro")]
REF = [("Qwen2.5-Coder-7B-Instruct（参照）", "base")]
SUPP = [("deepseek-v4.1-flash（教师，补充）", "dsv41flash")]
B, SEED = 10000, 2026
BIG = 0.20   # 「大规模出现」：M1 ≥ 20%（SEEDS_PLAN）


def sign(x: int) -> int:
    return (x > 0) - (x < 0)


def tau_b(x: list[int], y: list[int]) -> float:
    c = d = tx = ty = 0
    for i, j in combinations(range(len(x)), 2):
        sx, sy = sign(x[i] - x[j]), sign(y[i] - y[j])
        if sx == 0 and sy == 0:
            continue
        if sx == 0:
            tx += 1
        elif sy == 0:
            ty += 1
        elif sx == sy:
            c += 1
        else:
            d += 1
    den = math.sqrt((c + d + tx) * (c + d + ty))
    return (c - d) / den if den else float("nan")


def classify(ko: list[int], ks: list[int]) -> tuple[list, list]:
    """返回 (严格反转对, 并列变化对)，元素为模型下标对 (i, j)。"""
    flips, ties = [], []
    for i, j in combinations(range(len(ko)), 2):
        do, ds = ko[j] - ko[i], ks[j] - ks[i]
        if sign(do) * sign(ds) < 0:
            flips.append((i, j))
        elif (do == 0) != (ds == 0):
            ties.append((i, j))
    return flips, ties


def load_model(d: Path, tag: str, n: int) -> dict | None:
    paths = [d / f"cjb_pub_{tag}_HE.jsonl", d / f"res_pub_{tag}_HE.jsonl",
             d / f"res_pub_{tag}_strip_HE.jsonl", d / f"count_pub_{tag}.json"]
    if not all(p.exists() for p in paths):
        return None
    gen = [json.loads(l) for l in paths[0].open(encoding="utf-8") if l.strip()]
    ro, rs = load(paths[1]), load(paths[2])
    if len(ro) != n or set(ro) != set(rs):
        sys.exit(f"{tag}：判定条数 {len(ro)}/{len(rs)} 与 --n {n} 不符或题号不一致")
    cnt = json.loads(paths[3].read_text(encoding="utf-8"))
    has_usage = bool(gen) and "usage" in gen[0]
    outs = [(g.get("usage") or {}).get("completion_tokens") or 0 for g in gen]
    reas = [((g.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
            for g in gen]
    return {"ro": ro, "rs": rs, "cnt": cnt,
            "trunc": sum(g.get("status") == "truncated" for g in gen),
            "empty": sum(g.get("status") == "empty" for g in gen),
            "out_tok": sum(outs) / len(outs) if has_usage else None,
            "reas_tok": sum(reas) / len(reas) if has_usage else None}


def pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}"


def model_table(rows: list[tuple[str, dict]], n: int) -> None:
    print("| 模型 | M1 正则命中 | 实际剥离 | 入口冲突 | 恢复通过 | 反向 | 原样 Pass@1 | 剥离 Pass@1 | 差值 pp | 截断/空 | 平均输出 / 思考 token |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, m in rows:
        c = m["cnt"]
        ko, ks = sum(m["ro"].values()), sum(m["rs"].values())
        tok = "—" if m["out_tok"] is None else f"{m['out_tok']:.0f} / {m['reas_tok']:.0f}"
        big = " **≥20%**" if c["regex_hit"] >= BIG * n else ""
        print(f"| {name} | {c['regex_hit']}（{pct(c['regex_hit'], n)}%）{big} | {c['stripped']} | {c['conflict']} | "
              f"{c['recovered']} | {c['lost']} | {ko}（{pct(ko, n)}%） | {ks}（{pct(ks, n)}%） | "
              f"{100 * (ks - ko) / n:+.1f} | {m['trunc']}/{m['empty']} | {tok} |")


def sync_boot(models: list[dict], ids: list[str]) -> tuple[list[int], list[int]]:
    """按题同步重采样：每次抽同一组题号，同时用于所有模型和两种口径。"""
    vo = [[int(m["ro"][i]) for i in ids] for m in models]
    vs = [[int(m["rs"][i]) for i in ids] for m in models]
    rnd = random.Random(SEED)
    fs, ts = [], []
    n = len(ids)
    for _ in range(B):
        s = [rnd.randrange(n) for _ in range(n)]
        ko = [sum(v[k] for k in s) for v in vo]
        ks = [sum(v[k] for k in s) for v in vs]
        f, t = classify(ko, ks)
        fs.append(len(f))
        ts.append(len(t))
    return fs, ts


def q(xs: list[int], p: float) -> int:
    return sorted(xs)[int(p * (len(xs) - 1))]


def ranks(k: list[int]) -> list[int]:
    return [1 + sum(x > v for x in k) for v in k]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--n", type=int, default=164)
    ap.add_argument("--no-ref", action="store_true", help="不要求 Qwen 参照（冒烟用）")
    a = ap.parse_args()
    d = Path(a.dir)

    main_rows = []
    for name, tag in MAIN:
        m = load_model(d, tag, a.n)
        if m is None:
            sys.exit(f"主分析模型 {name}（{tag}）缺少文件，不出结果")
        main_rows.append((name, m))
    other = [(nm, load_model(d, tg, a.n)) for nm, tg in ([] if a.no_ref else REF) + SUPP]
    if not a.no_ref and other[0][1] is None:
        sys.exit("缺少 Qwen 参照（base）的评测产出")
    other = [(nm, m) for nm, m in other if m is not None]

    names = [nm for nm, _ in main_rows]
    models = [m for _, m in main_rows]
    ids = sorted(models[0]["ro"], key=lambda s: (len(s), s))
    if any(set(m["ro"]) != set(ids) for m in models):
        sys.exit("各模型题号集合不一致")
    ko = [sum(m["ro"].values()) for m in models]
    ks = [sum(m["rs"].values()) for m in models]
    flips, ties = classify(ko, ks)
    npairs = len(names) * (len(names) - 1) // 2

    print(f"# 实验 1a：公开模型 × 两种评测口径（{a.n} 题）\n")
    print("口径见 MODELS_PLAN.md。两种口径同一评测器、同一环境，只差是否剥离 `main()`。"
          "结论限定于本次生成、该提示、该基准（每题只生成一次）。\n")
    print("## 1. 各模型\n")
    model_table(main_rows, a.n)
    if other:
        print("\n参照与补充（不计入 F、T、τ-b）：\n")
        model_table(other, a.n)

    print("\n## 2. 排序\n")
    print(f"- 严格反转 F = **{len(flips)}/{npairs}** 对；并列变化 T = **{len(ties)}/{npairs}** 对")
    print(f"- Kendall τ-b（原样 vs 剥离，{len(names)} 个模型）= **{tau_b(ko, ks):.3f}**\n")
    rro, rrs = ranks(ko), ranks(ks)
    print("| 模型 | 原样通过 | 原样名次 | 剥离通过 | 剥离名次 |")
    print("|---|---|---|---|---|")
    for i in sorted(range(len(names)), key=lambda i: (-ks[i], -ko[i])):
        print(f"| {names[i]} | {ko[i]} | {rro[i]} | {ks[i]} | {rrs[i]} |")

    print("\n## 3. 成对差值 D（后者 − 前者，pp）\n")
    print("| 模型对 | 原样 D | 剥离 D | 类别 |")
    print("|---|---|---|---|")
    fset, tset = set(flips), set(ties)
    for i, j in combinations(range(len(names)), 2):
        cat = "**严格反转**" if (i, j) in fset else ("并列变化" if (i, j) in tset else "—")
        print(f"| {names[i]} vs {names[j]} | {100 * (ko[j] - ko[i]) / a.n:+.1f} | "
              f"{100 * (ks[j] - ks[i]) / a.n:+.1f} | {cat} |")

    if flips:
        print("\n严格反转对的区间与检验（bootstrap 95% CI，10000 次，种子 2026；McNemar 精确 p）：\n")
        print("| 模型对 | 原样 D [CI]（p） | 剥离 D [CI]（p） |")
        print("|---|---|---|")
        for i, j in flips:
            cells = []
            for key in ("ro", "rs"):
                x, y = models[i][key], models[j][key]
                lo, hi = boot_delta(x, y)
                _, _, _, p = mcnemar(x, y)
                cells.append(f"{100 * (sum(y.values()) - sum(x.values())) / a.n:+.1f} "
                             f"[{100 * lo:+.1f}, {100 * hi:+.1f}]（{p:.3g}）")
            print(f"| {names[i]} vs {names[j]} | {cells[0]} | {cells[1]} |")

    fs, ts = sync_boot(models, ids)
    print("\n## 4. 对题目构成的敏感性（按题同步重采样，10000 次，种子 2026）\n")
    print(f"- F：均值 {sum(fs) / B:.2f}，95% 区间 [{q(fs, 0.025)}, {q(fs, 0.975)}]，"
          f"P(F ≥ 1) = {sum(f >= 1 for f in fs) / B:.3f}")
    print(f"- T：均值 {sum(ts) / B:.2f}，95% 区间 [{q(ts, 0.025)}, {q(ts, 0.975)}]")

    print("\n## 5. 判定（§5，机械确定）\n")
    if flips:
        print(f"在本次生成中，评测口径使 {len(flips)}/{npairs} 对公开模型的排序严格反转。")
    else:
        print(f"未观察到严格反转。并列变化 {len(ties)}/{npairs} 对。")
    big = [nm for nm, m in main_rows if m["cnt"]["regex_hit"] >= BIG * a.n]
    print(f"\nM1 ≥ 20% 的模型：{'、'.join(big) if big else '无'}。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

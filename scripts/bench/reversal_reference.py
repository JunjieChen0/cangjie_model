#!/usr/bin/env python3
"""事后分析：修复与配方无关时，五个种子的 A/B 排名会反转几次。

只读已存档的生成与逐题判定。在仓库根目录运行：
    python scripts/bench/reversal_reference.py > results/analysis/reversal_reference.md

原样判定和每个种子的恢复总数固定，只改变恢复落在哪些输出上；概率为超几何分布精确值。
  主对照：只在剥离规则实际删改过的输出里等概率分配（没有多余入口的输出不可能被修好）。
  次对照：在 A、B 的全部原样失败里等概率分配。
另报 T：对题目重抽样时，原样差距变号或变为平局的比例。
"""
import json
import random
import sys
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed_replication import N, RAW, SEEDS, cell, tag  # noqa: E402
from strip_main_eval import strip_main  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def p_reverse(gap: int, pool_a: int, pool_b: int, n: int) -> float:
    """从 pool_a + pool_b 条输出中抽 n 条恢复，新差距与原差距严格反号的概率。"""
    return sum(comb(pool_b, k) * comb(pool_a, n - k)
               for k in range(n + 1) if gap * (gap + 2 * k - n) < 0) / comb(pool_a + pool_b, n)


def at_least(ps: list, m: int) -> float:
    dist = [1.0]
    for p in ps:
        dist = [(dist[i] if i < len(dist) else 0) * (1 - p) + (dist[i - 1] * p if i else 0)
                for i in range(len(dist) + 1)]
    return sum(dist[m:])


def p_task(a: dict, b: dict, reps: int = 10000) -> float:
    diff = [b[i] - a[i] for i in sorted(a)]
    gap, rnd = sum(diff), random.Random(2026)
    return sum(sum(rnd.choices(diff, k=N)) * gap <= 0 for _ in range(reps)) / reps


def edited_ids(t: str) -> set:
    rows = [json.loads(l) for l in (RAW / f"cjb_{t}_HE.jsonl").open(encoding="utf-8") if l.strip()]
    return {str(r["id"]) for r in rows if strip_main(r.get("generated_code") or "")[1]}


def self_test() -> None:
    assert p_reverse(1, 2, 2, 2) == 1 / 6        # 两次都给 A：C(2,2)/C(4,2)
    assert p_reverse(3, 5, 5, 2) == 0.0          # 恢复太少，不可能反转
    assert p_reverse(-1, 0, 4, 2) == 1.0         # 只有 B 可修，必然反转
    assert abs(at_least([0.5] * 5, 3) - 0.5) < 1e-12 and at_least([0.2, 0.3], 0) == 1.0


def main() -> None:
    self_test()
    print("| 种子 | 原样差距 | 剥离差距 | 删改 A/B | 恢复 A/B | 失败 A/B | 主对照 | 次对照 | T |")
    print("|---|---|---|---|---|---|---|---|---|")
    main_ref, second_ref, seen = [], [], 0
    for s in SEEDS:
        a, b = (cell(tag(s, g, "orig")) for g in "ab")
        ea, eb = (edited_ids(tag(s, g, "orig")) for g in "ab")
        for c, e in ((a, ea), (b, eb)):
            assert e <= set(c["raw"]) and not any(c["raw"][i] for i in e), "删改过的输出应全部原样失败"
            assert {i for i in c["raw"] if c["raw"][i] != c["st"][i]} <= e, "判定变化应只发生在删改过的输出"
        ka, kb = sum(a["raw"].values()), sum(b["raw"].values())
        gap, new = kb - ka, sum(b["st"].values()) - sum(a["st"].values())
        n = a["rescued"] + b["rescued"]
        assert new == gap + b["rescued"] - a["rescued"], "存在通过变失败"
        main_ref.append(p_reverse(gap, len(ea), len(eb), n))
        second_ref.append(p_reverse(gap, N - ka, N - kb, n))
        seen += gap * new < 0
        print(f"| {s} | {gap:+d} | {new:+d} | {len(ea)}/{len(eb)} | {a['rescued']}/{b['rescued']} | "
              f"{N-ka}/{N-kb} | {main_ref[-1]:.3g} | {second_ref[-1]:.2g} | {p_task(a['raw'], b['raw']):.3f} |")
    print(f"\n实际反转 {seen}/5。")
    for name, ps in (("主对照", main_ref), ("次对照", second_ref)):
        print(f"{name}：期望反转数 {sum(ps):.3f}；至少 1 次 {at_least(ps, 1):.3g}；至少 {seen} 次 {at_least(ps, seen):.2g}")


main()

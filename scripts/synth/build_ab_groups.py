#!/usr/bin/env python3
"""从 K 候选合成数据构建 A/B 两组 SFT 训练集。

主实验要回答：行为测试筛选是否比只筛编译错误提供更有效的监督。
为了让结论只归因于「准入规则」，两组必须：
  - 用同一批任务（T = 至少有 1 个行为一致候选的任务）
  - 每个任务各取 1 个候选（样本数相同）
  - token 预算配平

A 组（编译筛选）：候选只需 compile_ok
B 组（行为筛选）：候选必须 behavior_ok

两种 A 组变体：
  a  允许 A 组选到 behavior_ok 的候选 —— 测「准入策略」的差异（intent-to-treat），主分析
  b  A 组只选「编译通过但行为不一致」的候选 —— 两组数据完全不相交，作敏感性分析

候选有多于一个合格时用固定种子随机选，避免「第一个实现更规范」的位置偏差。
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

PROMPT_TEMPLATE = """下面是一段仓颉（Cangjie）编程语言的任务说明，请写出完整的仓颉代码。

任务：{task}

说明：
（无额外说明）

要求：代码必须包含 main 函数，能够被 cjc 编译并运行。
请只输出代码，不要解释。"""


def load_tasks(paths: list[str]) -> list[dict]:
    rows = []
    seen = set()
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("task_hash") in seen:
                    continue
                seen.add(r.get("task_hash"))
                rows.append(r)
    return rows


def pick(cands: list[dict], pred, rnd: random.Random) -> dict | None:
    ok = [c for c in cands if pred(c)]
    return rnd.choice(ok) if ok else None


def build(rows: list[dict], variant: str, seed: int) -> tuple[list[dict], list[dict], dict]:
    rnd_a = random.Random(seed)
    rnd_b = random.Random(seed + 1)

    group_a, group_b = [], []
    n_no_behavior = 0
    n_a_fallback = 0

    for r in rows:
        cands = r.get("candidates", [])
        # B 组候选
        cb = pick(cands, lambda c: c["behavior_ok"], rnd_b)
        if cb is None:
            n_no_behavior += 1
            continue  # 没有行为一致候选的任务，两组都不收

        # A 组候选：同一任务
        if variant == "a":
            ca = pick(cands, lambda c: c["compile_ok"], rnd_a)
        else:
            ca = pick(cands, lambda c: c["compile_ok"] and not c["behavior_ok"], rnd_a)
        if ca is None:
            # variant b 下该任务可能没有「仅编译通过」的候选
            n_a_fallback += 1
            continue

        instruction = PROMPT_TEMPLATE.format(task=r["instruction"])
        group_a.append({
            "instruction": instruction,
            "output": ca["code"],
            "task_id": r["task_id"],
            "package": r.get("package", ""),
            "group": "A",
            "variant": variant,
            "candidate_behavior_ok": ca["behavior_ok"],
        })
        group_b.append({
            "instruction": instruction,
            "output": cb["code"],
            "task_id": r["task_id"],
            "package": r.get("package", ""),
            "group": "B",
            "variant": variant,
            "candidate_behavior_ok": True,
        })

    stats = {
        "tasks_in": len(rows),
        "tasks_no_behavior": n_no_behavior,
        "tasks_a_unavailable": n_a_fallback,
        "pairs": len(group_a),
    }
    return group_a, group_b, stats


def build_policy(rows: list[dict], seed: int) -> tuple[list[dict], list[dict], dict]:
    """策略对比：两组从同一候选池出发，只改准入规则。

    A = 所有 compile_ok 的候选（模拟「只筛编译错误」）
    B = 所有 behavior_ok 的候选（模拟「还要求通过行为测试」）

    B 天然是 A 的子集，所以 A 需要按 token 预算下采样到 B 的规模。
    不做任务配对 —— 实测任务级区分度只有 4%，严格配对凑不出足够样本。
    """
    rnd = random.Random(seed)
    pool_a, pool_b = [], []
    seen_a, seen_b = set(), set()

    for r in rows:
        instruction = PROMPT_TEMPLATE.format(task=r["instruction"])
        for c in r.get("candidates", []):
            h = c.get("code_hash")
            if not h:
                continue
            if c["compile_ok"] and h not in seen_a:
                seen_a.add(h)
                pool_a.append({"instruction": instruction, "output": c["code"],
                               "task_id": r["task_id"], "package": r.get("package", ""),
                               "group": "A", "candidate_behavior_ok": c["behavior_ok"]})
            if c["behavior_ok"] and h not in seen_b:
                seen_b.add(h)
                pool_b.append({"instruction": instruction, "output": c["code"],
                               "task_id": r["task_id"], "package": r.get("package", ""),
                               "group": "B", "candidate_behavior_ok": True})

    rnd.shuffle(pool_a)
    rnd.shuffle(pool_b)
    stats = {
        "tasks_in": len(rows),
        "pool_A_compile_ok": len(pool_a),
        "pool_B_behavior_ok": len(pool_b),
    }
    return pool_a, pool_b, stats


def token_stats(groups: dict[str, list[dict]], tokenizer) -> dict:
    out = {}
    for name, rows in groups.items():
        total = 0
        for r in rows:
            text = r["instruction"] + r["output"]
            total += len(tokenizer(text, add_special_tokens=False)["input_ids"])
        out[name] = {"samples": len(rows), "tokens": total,
                     "mean_tokens": total / max(len(rows), 1)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--variant", choices=["a", "b"], default="a")
    ap.add_argument("--mode", choices=["paired", "policy"], default="paired",
                    help="paired=同任务严格配对（样本少）；policy=同一候选池只改准入规则（主分析）")
    ap.add_argument("--tokenizer", default=None,
                    help="模型路径；给了就统计 token 并做预算配平")
    ap.add_argument("--tolerance", type=float, default=0.02,
                    help="两组 token 差异允许比例，超出则从 token 多的一组剔除任务")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rows = load_tasks(args.inputs)
    if not rows:
        print("没有输入任务", file=sys.stderr)
        return 1

    if args.mode == "policy":
        ga, gb, stats = build_policy(rows, args.seed)
        suffix = "policy"
    else:
        ga, gb, stats = build(rows, args.variant, args.seed)
        suffix = args.variant

    tok = None
    if args.tokenizer:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(args.tokenizer, trust_remote_code=True)

    if tok is not None and ga and gb:
        ta = sum(len(tok(r["instruction"] + r["output"],
                         add_special_tokens=False)["input_ids"]) for r in ga)
        tb = sum(len(tok(r["instruction"] + r["output"],
                         add_special_tokens=False)["input_ids"]) for r in gb)
        # 以 token 少的一组为基准，从多的一组随机剔除任务直到差距在容差内
        if max(ta, tb) > 0:
            ratio = abs(ta - tb) / max(ta, tb)
            stats["token_ratio_before"] = ratio
            if ratio > args.tolerance:
                big, small = (ga, gb) if ta > tb else (gb, ga)
                big_t = max(ta, tb)
                small_t = min(ta, tb)
                rnd = random.Random(args.seed + 7)
                rnd.shuffle(big)
                while big and big_t > small_t * (1 + args.tolerance):
                    r = big.pop()
                    big_t -= len(tok(r["instruction"] + r["output"],
                                     add_special_tokens=False)["input_ids"])
                stats["token_ratio_after"] = abs(big_t - small_t) / max(big_t, small_t)
                stats["trimmed_tasks"] = len(ga) + len(gb) - len(big) * 2

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows_g in (("A", ga), ("B", gb)):
        p = out / f"sft_{name}{suffix}.jsonl"
        with p.open("w", encoding="utf-8") as f:
            for r in rows_g:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  {p}  {len(rows_g)} 条")

    print("\n=== 分组统计 ===")
    for k, v in stats.items():
        print(f"  {k:24s} {v}")

    if tok is not None:
        ts = token_stats({"A": ga, "B": gb}, tok)
        print("\n=== token 预算 ===")
        for k, v in ts.items():
            print(f"  {k}: {v['samples']} 条, {v['tokens']:,} token, "
                  f"均值 {v['mean_tokens']:.0f}")
        ra, rb = ts["A"]["tokens"], ts["B"]["tokens"]
        print(f"  差异: {abs(ra-rb)/max(ra,rb)*100:.2f}%")

    # A 组里有多少样本其实行为一致（variant a 的稀释程度）
    n_a_beh = sum(1 for r in ga if r["candidate_behavior_ok"])
    print(f"\n  A 组中行为一致的样本: {n_a_beh}/{len(ga)} "
          f"({100*n_a_beh/max(len(ga),1):.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

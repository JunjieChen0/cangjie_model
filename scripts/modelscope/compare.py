#!/usr/bin/env python3
"""对比基座与 LoRA 的生成结果，粗略判定输出的是哪种语言。

不做编译判定（魔搭上没有仓颉 SDK），只按语法特征做启发式归类。
真正的 pass@1 要在本地用 cjc 编译 + 比对 stdout。

注意 `main(` 不能作为仓颉特征 —— C 的 `int main()` 同样匹配。仓颉的强特征是
`func`、`import std./stdx.`、`: Int64` 这类类型标注、`mut func`。
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter

PATTERNS = {
    "cangjie": [
        r"\bfunc\s",
        r"\bimport\s+std[x]?\.",
        r":\s*(Int64|Int32|UInt8|UInt32|Float64|String|Bool)\b",
        r"\bmut\s+func\b",
        r"\bprintln\s*\(",
        r"\bArray\s*<",
        r"\bArrayList\s*<",
    ],
    "c": [
        r"#include\s*<",
        r"\bprintf\s*\(",
        r"\bvoid\s+\w+\s*\(",
        r"\bfork\s*\(\s*\)",
        r"\bint\s+main\s*\(",
    ],
    "python": [
        r"\bdef\s",
        r"\bprint\s*\(",
        r"\belif\b",
        r"\bimport\s+(os|sys|re|json|math|random)\b",
        r"\bself\.\w",
    ],
    "rust": [
        r"\bfn\s",
        r"\blet\s+mut\b",
        r"\bprintln!\s*\(",
        r"\bimpl\b",
        r"\bVec\s*<",
    ],
}

# 至少要有这么多条特征命中才下判断，避免单个偶然匹配（如一个 println）就定性
MIN_EVIDENCE = 2


def classify(code: str) -> tuple[str, dict]:
    scores = {
        lang: sum(len(re.findall(p, code)) for p in pats)
        for lang, pats in PATTERNS.items()
    }
    best = max(scores, key=scores.get)
    top = scores[best]
    if top < MIN_EVIDENCE:
        return "other", scores
    others = sorted((v for k, v in scores.items() if k != best), reverse=True)
    if others and others[0] == top:
        return "mixed", scores
    return best, scores


def load(path: str) -> dict:
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[(r["id"], r["sample"])] = r
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="runs/eval_base.jsonl")
    ap.add_argument("--sft", default="runs/eval_sft.jsonl")
    ap.add_argument("--show", type=int, default=2)
    ap.add_argument("--detail", action="store_true", help="逐条打印特征分")
    args = ap.parse_args()

    base = load(args.base)
    sft = load(args.sft)
    keys = sorted(set(base) & set(sft))
    print(f"共同评测项: {len(keys)}  (证据阈值: 至少 {MIN_EVIDENCE} 条特征)")

    tally = {"base": Counter(), "sft": Counter()}
    for k in keys:
        for tag, store in (("base", base), ("sft", sft)):
            lang, _ = classify(store[k]["generated_code"])
            tally[tag][lang] += 1

    langs = ["cangjie", "c", "python", "rust", "mixed", "other"]
    print("\n=== 输出语言归类 ===")
    print(f"{'语言':<10}{'基座':>6}{'LoRA':>6}")
    for lang in langs:
        print(f"{lang:<10}{tally['base'][lang]:>6}{tally['sft'][lang]:>6}")

    if args.detail:
        print("\n=== 逐条特征分 ===")
        for k in keys:
            lb, sb = classify(base[k]["generated_code"])[1], classify(sft[k]["generated_code"])[1]
            print(f"{k[0]:<10} 基座{cmp_str(lb)}  LoRA{cmp_str(sb)}")

    n = min(args.show, len(keys))
    if n:
        print(f"\n=== 前 {n} 条对照 ===")
        for k in keys[:n]:
            r = base[k]
            print("=" * 70)
            print(f"{k[0]} | {r['title']}")
            print("--- 参考代码 ---")
            print(r["reference_code"][:280])
            print("--- 基座 ---")
            print(base[k]["raw_output"][:400])
            print("--- LoRA ---")
            print(sft[k]["raw_output"][:400])
    return 0


def cmp_str(scores: dict) -> str:
    return "{" + ",".join(f"{k}:{v}" for k, v in scores.items() if v) + "}"


if __name__ == "__main__":
    raise SystemExit(main())

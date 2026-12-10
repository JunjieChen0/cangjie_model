#!/usr/bin/env python3
"""实验 1a 的剥离口径（MODELS_PLAN.md §4）：与原样口径同一评测器、同一环境，只差是否剥离 main()。

两步：
  prep   读生成文件，对每条 generated_code 用 strip_main（与 strip_main_eval.py 同一函数）剥离，
         写出全部条目（未命中的原样保留）。只写 id 与 generated_code，不带 raw_output，
         因此空代码在评测器里仍为空、判失败，不会回退去提取 raw_output。
  count  读生成文件、剥离文件与两份评测结果，输出每个模型的 Pass@1 与四个入口计数。

用法（评测目录，需有 eval_cangjiebench.py、strip_main_eval.py、HumanEval_Cangjie.jsonl；环境同 eval_tags.sh）：
  python3 strip_main_1a.py prep --gen cjb_pub_X_HE.jsonl --out cjb_pub_X_strip_HE.jsonl
  python3 eval_cangjiebench.py --gen cjb_pub_X_HE.jsonl       --bench HumanEval_Cangjie.jsonl --out res_pub_X_HE.jsonl       --stdx-dir $STDX/static/stdx
  python3 eval_cangjiebench.py --gen cjb_pub_X_strip_HE.jsonl --bench HumanEval_Cangjie.jsonl --out res_pub_X_strip_HE.jsonl --stdx-dir $STDX/static/stdx
  python3 strip_main_1a.py count --gen cjb_pub_X_HE.jsonl --strip cjb_pub_X_strip_HE.jsonl \
      --res-orig res_pub_X_HE.jsonl --res-strip res_pub_X_strip_HE.jsonl --out count_pub_X.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strip_main_eval import strip_main  # noqa: E402

MAIN = re.compile(r"\bmain\s*\(")            # M1 与历史统计（diag_main.py）同一正则
CONFLICT = "function 'main' has overload conflicts"  # cjc 的入口冲突报错


def read_jsonl(path: str) -> list[dict]:
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def by_id(path: str) -> dict:
    # 统一按字符串对齐：eval_cangjiebench 写整数 id，旧 strip_main_eval 写字符串 id
    return {str(r["id"]): r for r in read_jsonl(path)}


def cmd_prep(a: argparse.Namespace) -> int:
    n = hit = changed = 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in read_jsonl(a.gen):
            code = r.get("generated_code") or ""
            is_hit = bool(MAIN.search(code))
            new, ch = strip_main(code) if is_hit else (code, False)
            n += 1
            hit += is_hit
            changed += ch
            f.write(json.dumps({"id": r["id"], "generated_code": new, "stripped": ch},
                               ensure_ascii=False) + "\n")
    print(f"{a.gen}: {n} 条，正则命中 {hit}，实际剥离 {changed} -> {a.out}")
    return 0


def cmd_count(a: argparse.Namespace) -> int:
    gen, strip = by_id(a.gen), by_id(a.strip)
    ro, rs = by_id(a.res_orig), by_id(a.res_strip)
    ids = sorted(gen, key=lambda s: (len(s), s))
    missing = [i for i in ids if i not in strip or i not in ro or i not in rs]
    if missing:
        raise SystemExit(f"以下题号缺少剥离或评测结果：{missing[:10]}（共 {len(missing)}）")
    po = {i: ro[i]["verdict"] == "pass" for i in ids}
    ps = {i: rs[i]["verdict"] == "pass" for i in ids}
    c = {
        "gen": a.gen, "n": len(ids),
        "pass_orig": sum(po.values()), "pass_strip": sum(ps.values()),
        "regex_hit": sum(bool(MAIN.search(gen[i].get("generated_code") or "")) for i in ids),
        "stripped": sum(bool(strip[i]["stripped"]) for i in ids),
        # 只看评测器存下的首个报错（detail 截断）；冲突不是首个报错时会漏计，因此为下界
        "conflict": sum(ro[i]["verdict"] == "compile_error" and CONFLICT in (ro[i].get("detail") or "")
                        for i in ids),
        "recovered": sum(ps[i] and not po[i] for i in ids),
        "lost": sum(po[i] and not ps[i] for i in ids),
        "pass_orig_ids": [i for i in ids if po[i]],
        "pass_strip_ids": [i for i in ids if ps[i]],
    }
    Path(a.out).write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: v for k, v in c.items() if not k.endswith("_ids")})
    if c["lost"]:
        print(f"注意：{c['lost']} 题原样通过、剥离后失败，需逐条核查")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--gen", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_prep)
    p = sub.add_parser("count")
    for k in ("--gen", "--strip", "--res-orig", "--res-strip", "--out"):
        p.add_argument(k, required=True)
    p.set_defaults(fn=cmd_count)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""诊断：SFT 模型是否因为习惯性追加 main() 而在 CangjieBench 上失败。

HumanEval 的评测方式是「模型输出 + test」，而 test 自带 main()。
如果模型输出里也有 main()，编译时会报 main 重定义冲突 —— 这是格式问题，
不是能力问题。本脚本统计各模型输出中 main() 的出现率及对应的通过率。
"""

import json
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

MAIN = re.compile(r"\bmain\s*\(")


def load_gen(p):
    return {str(json.loads(l)["id"]): json.loads(l)
            for l in open(p, encoding="utf-8") if l.strip()}


def load_res(p):
    return {str(json.loads(l)["id"]): json.loads(l)["verdict"]
            for l in open(p, encoding="utf-8") if l.strip()}


MODELS = [
    ("base", "基座"),
    ("cpt", "CPT"),
    ("ab_a_base", "基座+A"),
    ("ab_b_base", "基座+B"),
    ("ab_a_cpt", "CPT+A"),
    ("ab_b_cpt", "CPT+B"),
    ("sftold", "基座+SFT旧"),
    ("sftold_cpt", "CPT+SFT旧"),
]

print("HumanEval：输出中含 main() 的比例，以及对应的 Pass@1")
print("=" * 86)
print("%-16s %8s %8s %12s %12s %10s" %
      ("模型", "有main", "无main", "含main通过率", "无main通过率", "总Pass@1"))
print("-" * 86)

for tag, name in MODELS:
    try:
        g = load_gen("cjb_%s_HE.jsonl" % tag)
        r = load_res("cjbres_%s_HE.jsonl" % tag)
    except FileNotFoundError:
        continue
    ids = [i for i in g if i in r]
    if not ids:
        continue
    has = [i for i in ids if MAIN.search(g[i].get("generated_code") or "")]
    no = [i for i in ids if i not in set(has)]
    ph = sum(1 for i in has if r[i] == "pass")
    pn = sum(1 for i in no if r[i] == "pass")
    rate_h = 100.0 * ph / len(has) if has else 0.0
    rate_n = 100.0 * pn / len(no) if no else 0.0
    total = 100.0 * (ph + pn) / len(ids)
    print("%-16s %8d %8d %11.1f%% %11.1f%% %9.1f%%" %
          (name, len(has), len(no), rate_h, rate_n, total))

print()
print("解读：若「含main」组通过率接近 0 而「无main」组正常，")
print("      说明 SFT 模型失败主要来自追加 main() 的格式冲突，而非能力不足。")

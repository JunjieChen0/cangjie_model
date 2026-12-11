#!/usr/bin/env python3
"""M1 漏检检查（导师第二轮意见 P0-1）：原实验 26 个存档 HumanEval 输出中不匹配 \\bmain\\s*\\( 的全部输出。

  python scripts/bench/miss_check.py > results/analysis/miss_check.md

检查两项：代码中是否出现 main 一词（可能是漏检的入口写法）；存档诊断中是否提到 'main' 或重载冲突。
"""
import glob
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN = re.compile(r"\bmain\s*\(")
WORD = re.compile(r"\bmain\b")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
ERR = re.compile(r"(?m)^error: (.+)$")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> int:
    n, word, diag = 0, [], []
    for g in sorted(glob.glob(str(REPO / "results/cangjiebench/cjb_*_HE.jsonl"))):
        tag = Path(g).name[len("cjb_"):-len("_HE.jsonl")]
        if tag.startswith(("ref", "test")):
            continue
        res = {str(r["id"]): r for r in map(json.loads, open(REPO / f"results/cangjiebench/cjbres_{tag}_HE.jsonl",
                                                             encoding="utf-8"))}
        for x in map(json.loads, open(g, encoding="utf-8")):
            code = x.get("generated_code") or ""
            if MAIN.search(code):
                continue
            n += 1
            i = str(x["id"])
            for line in code.splitlines():
                if WORD.search(line):
                    word.append((tag, i, line.strip()[:100]))
            d = ANSI.sub("", res[i].get("detail") or "")
            if "'main'" in d or "overload conflicts" in d:
                errs = [e for e in ERR.findall(d) if "main" in e or "overload" in e]
                diag.append((tag, i, res[i]["verdict"], "；".join(errs)[:160]))
    print("# M1 漏检检查（原实验，全量）\n")
    print(f"由 `scripts/bench/miss_check.py` 生成。范围：26 个存档 HumanEval 输出中不匹配 `\\bmain\\s*\\(` 的 {n} 条。\n")
    print(f"## 代码中出现 `main` 一词：{len(word)} 处\n\n| 标签 | 题号 | 所在行 |\n|---|---|---|")
    for t, i, l in word:
        print(f"| {t} | {i} | `{l}` |")
    print(f"\n## 存档诊断提到 `'main'` 或重载冲突：{len(diag)} 条\n\n| 标签 | 题号 | 判定 | 相关错误 |\n|---|---|---|---|")
    for t, i, v, e in diag:
        print(f"| {t} | {i} | {v} | {e} |")
    print("\n逐条判读见 `results/audit_review/README.md`「漏检检查」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

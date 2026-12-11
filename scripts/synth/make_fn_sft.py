#!/usr/bin/env python3
"""格式对照（FORMAT_PLAN.md）：把 Standalone SFT 数据转成「不声明入口」的 Function-only 版本。

转换只做两处、且只与输出契约有关：
  output：     行首 `main(` 改名为 `func runTask(`，函数体与其余代码一字不改；
  instruction：「要求：代码必须包含 main 函数…」一行换成「不要编写 main 函数，测试代码会调用 runTask」。
行数、行序、任务与 Standalone 完全相同，所以可以直接与已有 adapter 配对比较。

  python scripts/synth/make_fn_sft.py convert            # 生成 data/ab_{a,b}_fn/sft/*.jsonl 与 data/fn_report.json
  python scripts/synth/make_fn_sft.py pairs --out X.jsonl [--sample N --seed S]
        # 导出验证对：原程序 与 转换后程序 + 驱动 main，交给 verify_fn_sft.py 在评测机上比对
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "runTask"
OLD_REQ = "要求：代码必须包含 main 函数，能够被 cjc 编译并运行。"
NEW_REQ = f"要求：不要编写 main 函数；把程序入口逻辑写在 func {NAME}() 中，测试代码会提供 main 并调用 {NAME}()。代码必须能够被 cjc 编译并运行。"
MAIN = re.compile(r"(?m)^([ \t]*)main(\s*\()")
SIG = re.compile(r"(?m)^[ \t]*main\s*\(([^)]*)\)\s*(?::\s*(\w+))?")
GROUPS = {"a": "ab_a", "b": "ab_b"}
SPLITS = ("sft_train", "sft_eval")
INT_TYPES = ("Int8", "Int16", "Int32", "Int64", "UInt8", "UInt16", "UInt32", "UInt64")


def convert_row(r: dict) -> dict:
    out, n = MAIN.subn(rf"\1func {NAME}\2", r["output"])
    if n != 1 or r["instruction"].count(OLD_REQ) != 1 or re.search(rf"\b{NAME}\b", r["output"]):
        raise ValueError("不满足转换前提（main 个数 / 要求行 / 名字冲突）")
    return {**r, "instruction": r["instruction"].replace(OLD_REQ, NEW_REQ), "output": out}


def driver(output: str) -> str:
    """验证用驱动：按原 main 签名调用 runTask，保持退出码语义。"""
    params, ret = SIG.search(output).groups()
    call = f"{NAME}(args)" if params.strip() else f"{NAME}()"
    if ret in INT_TYPES:
        return f"\nmain({params}): {ret} {{\n    {call}\n}}\n"
    return f"\nmain({params}): Unit {{\n    {call}\n    return\n}}\n"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows_of(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]


def cmd_convert(_a) -> int:
    report = {"name": NAME, "old_req": OLD_REQ, "new_req": NEW_REQ, "files": {}}
    for src in GROUPS.values():
        for sp in SPLITS:
            ip = ROOT / "data" / src / "sft" / f"{sp}.jsonl"
            op = ROOT / "data" / f"{src}_fn" / "sft" / f"{sp}.jsonl"
            op.parent.mkdir(parents=True, exist_ok=True)
            rows = rows_of(ip)
            new = [convert_row(r) for r in rows]
            with op.open("w", encoding="utf-8", newline="\n") as f:
                for r in new:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            report["files"][f"{src}_fn/{sp}"] = {
                "rows": len(new), "src_sha256": sha(ip), "out_sha256": sha(op),
                "out_chars_delta": sum(len(n["output"]) - len(r["output"]) for r, n in zip(rows, new)),
                "instr_chars_delta": sum(len(n["instruction"]) - len(r["instruction"]) for r, n in zip(rows, new)),
            }
    rp = ROOT / "data" / "fn_report.json"
    rp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_pairs(a) -> int:
    items = []
    for g, src in GROUPS.items():
        for sp in SPLITS:
            orig = rows_of(ROOT / "data" / src / "sft" / f"{sp}.jsonl")
            conv = rows_of(ROOT / "data" / f"{src}_fn" / "sft" / f"{sp}.jsonl")
            for i, (o, c) in enumerate(zip(orig, conv)):
                items.append({"key": f"{g}/{sp}/{i}", "orig": o["output"],
                              "fn": c["output"] + driver(o["output"])})
    if a.sample:
        # 少见签名（带返回类型或参数）多抽一些，其余随机
        rnd = random.Random(a.seed)
        plain = re.compile(r"(?m)^[ \t]*main\s*\(\s*\)\s*(:\s*Unit\s*)?\{")
        rare = [x for x in items if not plain.search(x["orig"])]
        rest = [x for x in items if plain.search(x["orig"])]
        k = min(len(rare), a.sample // 3)
        items = rnd.sample(rare, k) + rnd.sample(rest, a.sample - k)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for x in items:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"{len(items)} 对 → {a.out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("convert")
    p = sub.add_parser("pairs")
    p.add_argument("--out", required=True)
    p.add_argument("--sample", type=int, default=0)
    p.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    return {"convert": cmd_convert, "pairs": cmd_pairs}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

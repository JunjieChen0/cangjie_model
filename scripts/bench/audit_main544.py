#!/usr/bin/env python3
"""544 个入口匹配样本的机制审计（导师意见 §7.2）。三步：

  1) 本地  python scripts/bench/audit_main544.py prep --out audit_items.jsonl
       从 26 个存档 HumanEval 标签取出 M1 匹配的候选，复现剥离（strip_main_eval.strip_main），做静态检查。
  2) 评测机（与 eval_cangjiebench.py 同目录，环境变量同 eval_tags.sh）
       python3 audit_main544.py compile --items audit_items.jsonl --bench HumanEval_Cangjie.jsonl \
           --out audit_diag.jsonl --stdx-dir $STDX/static/stdx
       原样与剥离两个程序各编译一次并保留完整诊断；能编译则运行测试。
  3) 本地  python scripts/bench/audit_main544.py classify --items audit_items.jsonl --diag audit_diag.jsonl \
           [--dump audit_rows.jsonl] > results/analysis/audit_main544.md
       按 E1–E8 分类，并列出需要人工复核的样本（全部恢复样本、E6 候选、E8）。
  4) 人工复核的清单、屏蔽材料与一致性统计见 scripts/bench/review.py。
  Fn 与公开归档：prep 加 --source fn --dir results/fn，或 --source ext --dir <公开归档评分目录>，API 模型用：--source pub1a --dir results/pub1a。其余步骤相同。

E 分类（对剥离后的程序）：E1 冲突解除且通过；E2 仍有重复入口或其他重复声明；E3 类型错误；E4 未定义符号或 API 错误；
E5 原样中已存在的其他语法错误；E6 剥离后新出现的语法错误（候选误删）；E7 能编译但测试失败或超时；E8 无法可靠归类；
另有 U：剥离规则未改动源码，不进入 E 分类。分类依据剥离后首个错误信息，是自动初筛，需人工复核。
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ANSI = re.compile(r"\x1b\[[0-9;]*m")
ERR = re.compile(r"(?m)^error: (.+)$")
MAIN = re.compile(r"\bmain\s*\(")
MAIN_CONFLICT = "function 'main' has overload conflicts"
CATS = [
    ("E2", re.compile(r"overload conflicts|redefinition|duplicate|already (been )?defined")),
    ("E3", re.compile(r"mismatched types|type mismatch|cannot convert|invalid (binary|unary) operator|"
                      r"cannot infer|unable to infer|incompatible|is not a subtype|return type|"
                      r"generic type should be used")),
    ("E4", re.compile(r"undeclared|not a member|cannot find|unknown|no matching|not found|"
                      r"package|import|cannot access|is not accessible|ambiguous|argument|parameter list")),
    ("SYN", re.compile(r"expected|unexpected|unclosed|unterminated|illegal|invalid token|missing")),
]
NAMES = {"E1": "冲突解除且通过", "E2": "仍有重复入口或其他重复声明", "E3": "类型错误", "E4": "未定义符号、API 或调用参数错误",
         "E5": "原样中已存在的其他语法错误", "E6": "剥离后新出现的语法错误（候选误删）",
         "E7": "能编译但测试失败或超时", "E8": "无法可靠归类", "U": "剥离规则未改动"}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def errors(diag: str) -> list[str]:
    return [m.strip() for m in ERR.findall(ANSI.sub("", diag or ""))]


def category(msg: str) -> str:
    """只匹配错误类型：引号内的标识符先抹去（如 'removeDuplicates' 不应触发 E2）。"""
    bare = re.sub(r"'[^']*'", "''", msg)
    for name, rx in CATS:
        if rx.search(bare):
            return name
    return "E8"


def jl(p) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


# ---------------------------------------------------------------- prep

def removed_part(code: str, stripped: str) -> str:
    """剥离只删除一段连续文本：返回被删除的部分。"""
    k = 0
    while k < len(stripped) and code[k] == stripped[k]:
        k += 1
    return code[k:k + len(code) - len(stripped)]


def sources(a) -> list[tuple[str, Path, Path, Path]]:
    """(标签, 生成文件, 原样判定, 剥离判定)。archive：26 个存档标签；fn / ext：--dir 下 eval_pub1a.sh 的产出。"""
    if a.source == "archive":
        out = []
        for g in sorted(glob.glob(str(REPO / "results/cangjiebench/cjb_*_HE.jsonl"))):
            tag = Path(g).name[len("cjb_"):-len("_HE.jsonl")]
            if not tag.startswith(("ref", "test")):
                out.append((tag, Path(g), REPO / f"results/cangjiebench/cjbres_{tag}_HE.jsonl",
                            REPO / f"results/stripped/cjbres_stripped_{tag}_HE.jsonl"))
        return out
    d = Path(a.dir)
    out = []
    for g in sorted(d.glob(f"cjb_pub_{'' if a.source == 'pub1a' else a.source}*_HE.jsonl")):
        tag = g.name[len("cjb_pub_"):-len("_HE.jsonl")]
        if not tag.endswith("_strip"):
            out.append((tag, g, d / f"res_pub_{tag}_HE.jsonl", d / f"res_pub_{tag}_strip_HE.jsonl"))
    return out


def cmd_prep(a) -> int:
    sys.path.insert(0, str(HERE))
    from strip_main_eval import strip_main
    if a.source != "archive" and not a.dir:
        sys.exit("--source fn/ext 需要 --dir")
    bench = {str(x["id"]): x for x in jl(REPO / "results/benchmark/HumanEval_Cangjie.jsonl")}
    n = 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as fo:
        for tag, g, rp, sp in sources(a):
            raw = {str(x["id"]): x["verdict"] for x in jl(rp)}
            st = {str(x["id"]): x["verdict"] for x in jl(sp)}
            for x in jl(g):
                code = x.get("generated_code") or ""
                if not MAIN.search(code):
                    continue
                i = str(x["id"])
                s, edited = strip_main(code)
                fn = re.search(r"func\s+(\w+)", bench[i]["prompt"])
                target = fn.group(1) if fn else ""
                rem = removed_part(code, s) if edited else ""
                fo.write(json.dumps({
                    "tag": tag, "id": i, "raw_src": code, "strip_src": s, "edited": edited,
                    "archived_raw": raw[i], "archived_strip": st[i], "target": target,
                    "target_in_raw": bool(target) and bool(re.search(rf"\bfunc\s+{target}\b", code)),
                    "target_kept": bool(target) and bool(re.search(rf"\bfunc\s+{target}\b", s)),
                    "main_left": len(MAIN.findall(s)) if edited else None,
                    "removed_lines": rem.count("\n") + 1 if edited else 0,
                    "removed_has_target": bool(target) and bool(re.search(rf"\bfunc\s+{target}\b", rem)),
                }, ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} 个匹配样本 → {a.out}")
    return 0


# ---------------------------------------------------------------- compile（评测机）

def build(program: str, a) -> dict:
    from eval_cangjiebench import STDX_LIBS, decode
    with tempfile.TemporaryDirectory() as d:
        Path(d, "main.cj").write_text(program, encoding="utf-8")
        link = f"-L{a.stdx_dir} " + " ".join(f"-l{x}" for x in STDX_LIBS) + " -ldl"
        env = {"PATH": "/usr/bin:/bin", "HOME": d}
        for k in ("LD_LIBRARY_PATH", "CANGJIE_HOME", "CANGJIE_PATH"):
            if os.environ.get(k):
                env[k] = os.environ[k]
        try:
            p = subprocess.run([a.cjc, "main.cj", "-o", "prog", "--import-path", a.stdx_dir, "--link-options", link],
                               cwd=d, capture_output=True, timeout=120, env=env)
        except subprocess.TimeoutExpired:
            return {"verdict": "compile_timeout", "diag": ""}
        diag = decode(p.stderr) + decode(p.stdout)
        if p.returncode != 0:
            return {"verdict": "compile_error", "diag": diag}
        try:
            r = subprocess.run(["./prog"], cwd=d, capture_output=True, timeout=20, env=env, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"verdict": "run_timeout", "diag": diag}
        return {"verdict": "pass" if r.returncode == 0 else "assert_failed", "diag": diag}


def cmd_compile(a) -> int:
    from concurrent.futures import ThreadPoolExecutor
    tests = {str(x["id"]): x["test"] for x in jl(a.bench)}
    items = jl(a.items)

    def one(x):
        r = build(x["raw_src"] + "\n" + tests[x["id"]], a)
        s = build(x["strip_src"] + "\n" + tests[x["id"]], a)
        return {"tag": x["tag"], "id": x["id"], "raw_verdict": r["verdict"], "raw_diag": r["diag"],
                "strip_verdict": s["verdict"], "strip_diag": s["diag"]}

    with open(a.out, "w", encoding="utf-8") as fo, ThreadPoolExecutor(a.workers) as ex:
        for k, res in enumerate(ex.map(one, items), 1):
            fo.write(json.dumps(res, ensure_ascii=False) + "\n")
            if k % 50 == 0:
                print(f"{k}/{len(items)}", flush=True)
    return 0


# ---------------------------------------------------------------- classify

def classify(x: dict, d: dict) -> tuple[str, str]:
    if not x["edited"]:
        return "U", "剥离规则未改动"
    if d["strip_verdict"] == "pass":
        return "E1", ""
    if d["strip_verdict"] in ("assert_failed", "run_timeout"):
        return "E7", d["strip_verdict"]
    errs = errors(d["strip_diag"])
    if not errs:
        return "E8", "无可解析的诊断"
    cat = category(errs[0])
    if cat == "SYN":
        return ("E5", errs[0]) if errs[0] in set(errors(d["raw_diag"])) else ("E6", errs[0])
    return cat, errs[0]


def build_rows(items: list[dict], diags: dict) -> list[dict]:
    keep = ("tag", "id", "edited", "archived_raw", "archived_strip", "target", "target_in_raw", "target_kept",
            "main_left", "removed_lines", "removed_has_target")
    rows = []
    for x in items:
        d = diags[(x["tag"], x["id"])]
        cat, why = classify(x, d)
        raw_errs = set(errors(d["raw_diag"]))
        rows.append({**{f: x[f] for f in keep}, "raw_verdict": d["raw_verdict"], "strip_verdict": d["strip_verdict"],
                     "cat": cat, "why": why,
                     "raw_main_conflict": MAIN_CONFLICT in ANSI.sub("", d["raw_diag"]),
                     "strip_main_conflict": MAIN_CONFLICT in ANSI.sub("", d["strip_diag"]),
                     "new_errors": [e for e in errors(d["strip_diag"]) if e not in raw_errs]})
    return rows


def report(rows: list[dict]) -> None:
    n = len(rows)
    agree = sum(r["raw_verdict"] == r["archived_raw"] and r["strip_verdict"] == r["archived_strip"] for r in rows)
    ed = [r for r in rows if r["edited"]]
    print("# 544 个入口匹配样本的机制审计\n")
    print("由 `scripts/bench/audit_main544.py` 生成。统一环境（腾讯云，cjc 1.0.6，静态 stdx）重新编译原样与剥离两个程序，"
          "保留完整诊断。分类依据剥离后首个错误信息，是自动初筛。\n")
    print("分类规则修订一次（首次运行后、人工复核前）：匹配前抹去引号内标识符（原先 `undeclared identifier 'remove_duplicates'` 因名字含 duplicate 被误归 E2）；"
          "调用参数错误（missing/extra argument、parameter list）归入 E4，泛型缺类型实参归入 E3。判定与计数不受影响。\n")
    print(f"- 样本 {n}；重编判定与存档判定（原样、剥离）同时一致：{agree}/{n}")
    print(f"- 原样诊断含 `{MAIN_CONFLICT}`：{sum(r['raw_main_conflict'] for r in rows)}；"
          f"剥离后仍含：{sum(r['strip_main_conflict'] for r in rows)}")
    print(f"- 被改动 {len(ed)}；原样中就没有目标函数（模型改了函数名）{sum(not r['target_in_raw'] for r in ed)}；"
          f"目标函数在剥离后仍存在 {sum(r['target_kept'] for r in ed)}/{sum(r['target_in_raw'] for r in ed)}（原样中存在者）；"
          f"被删片段含目标函数定义 {sum(r['removed_has_target'] for r in ed)}；"
          f"剥离后仍含 `main(` {sum((r['main_left'] or 0) > 0 for r in ed)}")
    print("\n## 分类\n\n| 类别 | 含义 | 数量 |\n|---|---|---|")
    cnt = Counter(r["cat"] for r in rows)
    for k in NAMES:
        print(f"| {k} | {NAMES[k]} | {cnt.get(k, 0)} |")
    ce = [r for r in ed if r["strip_verdict"] == "compile_error"]
    print(f"\n剥离后仍编译失败的改动样本 {len(ce)} 个；出现原样诊断中没有的新错误 {sum(bool(r['new_errors']) for r in ce)} 个"
          "（cjc 可能在首批错误后停止报告，新错误不一定由剥离引入）。")
    print("\n### 各类首个错误信息（前 5 种，引号内名称已抹去）\n")
    for k in ("E2", "E3", "E4", "E5", "E6", "E8"):
        c = Counter(re.sub(r"'[^']*'", "'…'", r["why"]) for r in rows if r["cat"] == k).most_common(5)
        if c:
            print(f"- {k}：" + "；".join(f"{m}（{v}）" for m, v in c))
    e1 = [r for r in rows if r["cat"] == "E1"]
    print("\n## 人工复核清单\n")
    print("导师要求两位作者独立复核。逐条记录（含是否保留目标函数、删除行数、新错误）见 `--dump` 输出，源码见 items 文件。\n")
    print(f"- 全部恢复样本（E1）：{len(e1)} 个；自动检查：目标函数保留 {sum(r['target_kept'] for r in e1)}/{len(e1)}，"
          f"被删片段含目标函数 {sum(r['removed_has_target'] for r in e1)}")
    for k in ("E6", "E8"):
        sel = [r for r in rows if r["cat"] == k]
        print(f"- {k}：{len(sel)} 个" + ("：" + "，".join(f"{r['tag']}#{r['id']}" for r in sel) if sel else ""))


def cmd_classify(a) -> int:
    items = jl(a.items)
    diags = {(d["tag"], d["id"]): d for d in jl(a.diag)}
    rows = build_rows(items, diags)
    report(rows)
    if a.dump:
        with open(a.dump, "w", encoding="utf-8", newline="\n") as fo:
            for r in rows:
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--out", required=True)
    p.add_argument("--source", choices=("archive", "fn", "ext", "pub1a"), default="archive",
                   help="archive：原 26 个存档标签（默认）；fn / ext / pub1a：--dir 下的 Fn、公开归档或 API 模型评分产出")
    p.add_argument("--dir")
    p = sub.add_parser("compile")
    for k in ("--items", "--bench", "--out", "--stdx-dir"):
        p.add_argument(k, required=True)
    p.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    p.add_argument("--workers", type=int, default=4)
    p = sub.add_parser("classify")
    p.add_argument("--items", required=True)
    p.add_argument("--diag", required=True)
    p.add_argument("--dump")
    a = ap.parse_args()
    return {"prep": cmd_prep, "compile": cmd_compile, "classify": cmd_classify}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

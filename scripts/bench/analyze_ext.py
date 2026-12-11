#!/usr/bin/env python3
"""CangjieBench 公开归档的配对重评（EXT_PLAN.md，统计前写定）。

  python scripts/bench/analyze_ext.py convert --src <CangjieBench>/Results --out <dir>
      把 56 个 HumanEval 格子转成 cjb_pub_ext_<设置>_<模型>_HE.jsonl（id 为整数，与基准一致；generated_code），并写 ext_tags.txt。
  （评测机）bash eval_pub1a.sh $(cat ext_tags.txt)
  python scripts/bench/analyze_ext.py report --src <CangjieBench>/Results --dir <dir> > results/analysis/ext.md
  只用存档计数重算（不需要评分产出）：report --src ... --from-counts results/ext
  敏感性（事后）：--exclude-task ext_t2c_syntax:32 在该设置的所有模型中去掉这道题（可重复）
"""
import argparse
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_pub1a import B, classify, load_model, q, sync_boot, tau_b  # noqa: E402

N = 164
TASKS = {"Text_to_Code": "t2c", "Code_to_Code": "c2c"}
METHODS = {"Direct": "direct", "Syntax_Constrained": "syntax", "RAG(Code)": "ragcode",
           "RAG(Doc)": "ragdoc", "Agent": "agent"}
FILE = re.compile(r"^(.+?)_HumanEval(?:_code|_doc)?\.jsonl$")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def cells(src: Path) -> list[dict]:
    out = []
    for task, ts in TASKS.items():
        for method, ms in METHODS.items():
            for f in sorted(glob.glob(str(src / task / method / "*.jsonl"))):
                m = FILE.match(Path(f).name)
                if not m:
                    continue
                model = m.group(1)
                tag = f"ext_{ts}_{ms}_{re.sub(r'[^A-Za-z0-9.-]', '-', model)}"
                out.append({"setting": f"{task} / {method}", "model": model, "tag": tag, "path": Path(f)})
    return out


def jl(p) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def cmd_convert(a) -> int:
    cs = cells(Path(a.src))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for c in cs:
        rows = jl(c["path"])
        if len(rows) != N or len({str(r["id"]) for r in rows}) != N:
            sys.exit(f"{c['path']}：不是 {N} 个唯一题号")
        with open(out / f"cjb_pub_{c['tag']}_HE.jsonl", "w", encoding="utf-8", newline="\n") as fo:
            for r in rows:
                fo.write(json.dumps({"id": int(r["id"]), "generated_code": r.get("solution") or ""},
                                    ensure_ascii=False) + "\n")
    (out / "ext_tags.txt").write_text(" ".join(c["tag"] for c in cs) + "\n", encoding="utf-8")
    print(f"{len(cs)} 个格子 → {out}")
    return 0


def upstream_pass(c: dict) -> dict:
    rec = Path(str(c["path"]) + ".records.jsonl")
    return {str(r["id"]): str(r.get("passed")) == "True" for r in jl(rec)} if rec.exists() else {}


def load_counts(d: Path, tag: str) -> dict | None:
    """从存档计数（pass_orig_ids / pass_strip_ids）重建逐题判定；未列出的题号为失败。"""
    p = d / f"count_pub_{tag}.json"
    if not p.exists():
        return None
    cnt = json.loads(p.read_text(encoding="utf-8"))
    po, ps = set(cnt["pass_orig_ids"]), set(cnt["pass_strip_ids"])
    ids = [str(i) for i in range(cnt["n"])]
    return {"ro": {i: i in po for i in ids}, "rs": {i: i in ps for i in ids}, "cnt": cnt}


def setting_report(name: str, group: list[dict], d: Path, from_counts: bool,
                   exclude: dict[str, set[str]]) -> tuple[int, int, int]:
    models = []
    for c in group:
        m = load_counts(d, c["tag"]) if from_counts else load_model(d, c["tag"], N)
        if m is None:
            sys.exit(f"{c['tag']} 缺少评分产出")
        models.append(m)
    drop = set().union(*[v for k, v in exclude.items() if group[0]["tag"].startswith(k + "_")] or [set()])
    if drop:
        for m in models:
            m["ro"] = {i: v for i, v in m["ro"].items() if i not in drop}
            m["rs"] = {i: v for i, v in m["rs"].items() if i not in drop}
    ko = [sum(m["ro"].values()) for m in models]
    ks = [sum(m["rs"].values()) for m in models]
    flips, ties = classify(ko, ks)
    npairs = len(models) * (len(models) - 1) // 2
    print(f"\n## {name}（{len(models)} 个模型，{npairs} 对）\n")
    if drop:
        print(f"（敏感性：所有模型去掉题号 {', '.join(sorted(drop, key=int))}）\n")
    print("| 模型 | M1 | 原样 | 剥离 | 恢复 | 反向 | 原样含入口冲突 | 上游判定一致 |\n|---|---|---|---|---|---|---|---|")
    for c, m in zip(group, models):
        k, ro, rs = m["cnt"], m["ro"], m["rs"]
        up = upstream_pass(c)
        agree = f"{sum(up[i] == ro[i] for i in ro)}/{len(ro)}" if up else "—"
        rec = sum(rs[i] and not ro[i] for i in ro)
        lost = sum(ro[i] and not rs[i] for i in ro)
        print(f"| {c['model']} | {k['regex_hit']} | {sum(ro.values())} | {sum(rs.values())} | {rec} | "
              f"{lost} | {k['conflict']} | {agree} |")
    print(f"\n- 严格反转 F = {len(flips)}/{npairs}；并列变化 T = {len(ties)}/{npairs}；Kendall τ-b = {tau_b(ko, ks):.3f}")
    for i, j in flips:
        ri, rj = (sum(m["rs"][x] and not m["ro"][x] for x in m["ro"]) for m in (models[i], models[j]))
        print(f"  - 反转：{group[i]['model']} vs {group[j]['model']}：原样 {ko[i]}:{ko[j]}，剥离 {ks[i]}:{ks[j]}；"
              f"恢复 {ri} / {rj}")
    ids = sorted(models[0]["ro"], key=lambda s: (len(s), s))
    fs, ts = sync_boot(models, ids)
    print(f"- 按题同步重采样（{B} 次，种子 2026）：F 均值 {sum(fs) / B:.2f}，95% 区间 [{q(fs, 0.025)}, {q(fs, 0.975)}]，"
          f"P(F≥1) = {sum(f >= 1 for f in fs) / B:.3f}；T 均值 {sum(ts) / B:.2f}")
    return len(flips), len(ties), sum(m["cnt"]["regex_hit"] for m in models)


def cmd_report(a) -> int:
    if (a.dir is None) == (a.from_counts is None):
        sys.exit("--dir 与 --from-counts 二选一")
    cs, d = cells(Path(a.src)), Path(a.dir or a.from_counts)
    settings: dict[str, list[dict]] = {}
    for c in cs:
        settings.setdefault(c["setting"], []).append(c)
    print("# CangjieBench 公开归档的配对重评（HumanEval）\n")
    print("由 `scripts/bench/analyze_ext.py` 生成，口径见 `EXT_PLAN.md`（统计前写定）。上游提交 "
          "`68ed8f1cd96d5139a10de8da55561dcf7fd82dc3`；在本仓库统一环境重评原样与剥离两种口径，"
          "不调用任何模型。「上游判定一致」为本环境原样判定与上游 `passed` 相同的题数。")
    exclude: dict[str, set[str]] = {}
    for e in a.exclude_task:
        k, _, i = e.partition(":")
        exclude.setdefault(k, set()).add(i)
    summary = []
    for name, group in settings.items():
        f, t, m1 = setting_report(name, group, d, a.from_counts is not None, exclude)
        summary.append((name, len(group), f, t, m1))
    print("\n## 汇总\n\n| 设置 | 模型数 | F | T | M1 合计 |\n|---|---|---|---|---|")
    for name, k, f, t, m1 in summary:
        print(f"| {name} | {k} | {f} | {t} | {m1} |")
    print(f"\n共 {len(summary)} 个设置，F≥1 的设置 {sum(s[2] >= 1 for s in summary)} 个。"
          "M1 在方法之间的差异只作描述（EXT_PLAN §3）。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("convert")
    p.add_argument("--src", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--src", required=True)
    p.add_argument("--dir", help="含 cjb_pub_/res_pub_/count_pub_ 的评分目录")
    p.add_argument("--from-counts", help="只用存档计数重算，如 results/ext")
    p.add_argument("--exclude-task", action="append", default=[], metavar="TAGPREFIX:ID",
                   help="敏感性分析：在该设置的所有模型中去掉这道题，如 ext_t2c_syntax:32")
    a = ap.parse_args()
    return {"convert": cmd_convert, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

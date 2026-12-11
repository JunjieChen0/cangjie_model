#!/usr/bin/env python3
"""恢复样本的双人独立人工审核：冻结清单、生成屏蔽材料、计算一致性（规程见 results/audit_review/PROTOCOL.md）。

  python scripts/bench/review.py freeze --ext-dir runs/_ext_audit --packet-dir runs/_review
      合并四个样本集的自动初筛结果，按规程选出 Tier 1、Tier 2 抽样与试审样本，写出：
      results/audit_review/review_key.csv      未屏蔽的对照表（审核完成前审核者不得查看）
      results/audit_review/reviewer_{A,B}.csv  空白标注表（只有审核编号）
      results/audit_review/pilot_{A,B}.csv     试审标注表
      results/audit_review/freeze.json         种子、计数与全部文件哈希
      <packet-dir>/packet.md、pilot.md          屏蔽后的审核材料（含上游生成文本，不进仓库）
  python scripts/bench/review.py stats [--consensus results/audit_review/consensus.csv]
      用两位作者协商前的独立标注计算一致率、各类频数、混淆矩阵与 Cohen's κ；给出共识后的升级判断。
"""
import argparse
import csv
import difflib
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "results/audit_review"
SEED, PILOT_SEED, T2_SAMPLE, N_PILOT = 2026, 2027, 20, 10
ANSI = re.compile(r"\x1b\[[0-9;]*m")
TMP = re.compile(r"/tmp/[^/\s]+/")

# 样本集：(items, diag, 已提交的 rows)。ext 的 items/diag 含上游生成文本，位于仓库外（{ext}）。
SETS = {
    "archive": ("results/audit_main544/audit_items.jsonl", "results/audit_main544/audit_diag.jsonl", None),
    "fn": ("results/audit_fn/audit_items.jsonl", "results/audit_fn/audit_diag.jsonl", "results/audit_fn/audit_rows.jsonl"),
    "ext": ("{ext}/audit_items.jsonl", "{ext}/audit_diag.jsonl", "results/audit_review/ext_rows.jsonl"),
    "pub1a": ("results/audit_pub1a/audit_items.jsonl", "results/audit_pub1a/audit_diag.jsonl",
              "results/audit_pub1a/audit_rows.jsonl"),
}
# Tier 1 标签（各集的 E6/E8 总是 Tier 1）。理由见 PROTOCOL.md §2。
TIER1 = {
    "archive": re.compile(r".*"),
    "fn": re.compile(r"^fn7_[ab]_cpt_nm$"),  # Fn nomain 种子 7 的并列变化
    "ext": re.compile(r"^ext_(c2c_syntax_(gpt-5|Qwen3-Coder-480B-A35B-Instruct)"
                      r"|t2c_syntax_(Qwen3-Coder-480B-A35B-Instruct|Qwen3-235B-A22B-Instruct-2507)"
                      r"|t2c_ragdoc_ERNIE-4\.5-300B-A47B)$"),  # 5 个严格反转对 + T2C RAG(Doc) 的并列变化
    "pub1a": re.compile(r".*"),
}
ANN_COLS = ["review_id", "item_type", "deletion", "mechanism", "e6_origin", "final_cat", "minutes", "notes"]
LEVELS = {"deletion": ["Y", "N", "?"], "mechanism": ["entry_only", "entry_plus", "other", "uncertain"],
          "e6_origin": ["introduced", "pre_existing_revealed", "unknown"],
          "final_cat": ["E3", "E4", "E5", "E7", "unclassifiable"]}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def jl(p) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def path(p: str, ext_dir: str) -> Path:
    return REPO / p.format(ext=ext_dir)  # ext_dir 为绝对路径时 REPO / 绝对路径 = 绝对路径


def load_set(name: str, ext_dir: str) -> list[dict]:
    """返回该集的复核对象：存档恢复（原样失败、剥离通过）或自动分类为 E6/E8。"""
    sys.path.insert(0, str(HERE))
    from audit_main544 import build_rows
    ip, dp, rp = SETS[name]
    items = jl(path(ip, ext_dir))
    diags = {(d["tag"], d["id"]): d for d in jl(path(dp, ext_dir))}
    rows = build_rows(items, diags)
    if rp:  # 与已提交的分类结果核对，防止输入被替换
        saved = {(r["tag"], r["id"]): r["cat"] for r in jl(REPO / rp)}
        if len(saved) != len(rows) or any(saved[(r["tag"], r["id"])] != r["cat"] for r in rows):
            sys.exit(f"{name}：分类与 {rp} 不一致")
    by = {(x["tag"], x["id"]): x for x in items}
    out = []
    for r in rows:
        recovered = r["archived_raw"] != "pass" and r["archived_strip"] == "pass"
        if recovered or r["cat"] in ("E6", "E8"):
            k = (r["tag"], r["id"])
            out.append({"set": name, "tag": r["tag"], "id": r["id"], "cat": r["cat"],
                        "item_type": "recovered" if recovered else r["cat"],
                        "tier": 1 if r["cat"] in ("E6", "E8") or TIER1[name].search(r["tag"]) else 2,
                        "item": by[k], "diag": diags[k]})
    return out


def select(all_rows: list[dict]) -> list[dict]:
    """Tier 1 全部；Tier 2 每集在排序后的池中按种子 2026 无放回抽 20 条。再统一打乱编号。"""
    key = lambda r: (r["set"], r["tag"], int(r["id"]))
    for name in SETS:
        pool = sorted((r for r in all_rows if r["set"] == name and r["tier"] == 2), key=key)
        pick = {(r["tag"], r["id"]) for r in random.Random(SEED).sample(pool, min(T2_SAMPLE, len(pool)))}
        for r in pool:
            r["sample"] = int((r["tag"], r["id"]) in pick)
    for r in all_rows:
        r.setdefault("sample", 1)
    chosen = sorted((r for r in all_rows if r["tier"] == 1 or r["sample"]), key=key)
    random.Random(SEED).shuffle(chosen)
    for k, r in enumerate(chosen, 1):
        r["review_id"] = f"R{k:03d}"
    return chosen


def pilot(chosen: list[dict]) -> list[dict]:
    """试审：按（样本集, 类型）分层，每层 1 条，不足 10 条时从其余条目补足；种子 2027。"""
    rnd = random.Random(PILOT_SEED)
    strata: dict = {}
    for r in sorted(chosen, key=lambda r: r["review_id"]):
        strata.setdefault((r["set"], r["item_type"]), []).append(r)
    pick = [rnd.choice(v) for _, v in sorted(strata.items())][:N_PILOT]
    rest = [r for r in sorted(chosen, key=lambda r: r["review_id"]) if r not in pick]
    pick += rnd.sample(rest, N_PILOT - len(pick))
    return sorted(pick, key=lambda r: r["review_id"])


def clean(diag: str) -> str:
    return TMP.sub("/tmp/…/", ANSI.sub("", diag or "")).strip() or "（无输出）"


def entry(r: dict, tests: dict) -> str:
    x, d = r["item"], r["diag"]
    raw, st = x["raw_src"], x["strip_src"]
    num = "\n".join(f"{k:4d} | {s}" for k, s in enumerate(raw.split("\n"), 1))
    diff = "".join(difflib.unified_diff(raw.splitlines(True), st.splitlines(True), "原始候选", "剥离后", n=3)) or "（无改动）\n"
    hint = {"recovered": "原样失败、剥离后通过", "E6": "剥离后出现原样诊断中没有的语法错误", "E8": "自动规则无法归类"}
    return (f"\n---\n\n## {r['review_id']}（题号 {r['id']}；{hint[r['item_type']]}）\n\n"
            f"目标函数：`{x['target']}`；判定：原样 `{d['raw_verdict']}` → 剥离 `{d['strip_verdict']}`\n\n"
            f"### 原始候选（完整，带行号）\n\n```\n{num}\n```\n\n### 精确 diff\n\n```diff\n{diff}```\n\n"
            f"### 剥离后程序\n\n```\n{st}\n```\n\n### 测试驱动\n\n```\n{tests[r['id']]}\n```\n\n"
            f"### 原样完整诊断\n\n```\n{clean(d['raw_diag'])}\n```\n\n### 剥离后完整诊断\n\n```\n{clean(d['strip_diag'])}\n```\n")


def write_packet(p: Path, rows: list[dict], tests: dict, title: str) -> None:
    with open(p, "w", encoding="utf-8", newline="\n") as fo:
        fo.write(f"# {title}\n\n共 {len(rows)} 条，按审核编号排序。模型、种子、样本集与层级已屏蔽。"
                 "判定标准见 PROTOCOL.md §3；标注只写入自己的标注表。\n")
        for r in sorted(rows, key=lambda r: r["review_id"]):
            fo.write(entry(r, tests))


def write_csv(p: Path, cols: list[str], rows: list[dict]) -> None:
    with open(p, "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.DictWriter(fo, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def cmd_freeze(a) -> int:
    tests = {str(x["id"]): x["test"] for x in jl(REPO / "results/benchmark/HumanEval_Cangjie.jsonl")}
    all_rows = [r for name in SETS for r in load_set(name, a.ext_dir)]
    chosen = select(all_rows)
    pil = pilot(chosen)
    pids = {r["review_id"] for r in pil}
    for r in chosen:
        r["pilot"] = int(r["review_id"] in pids)
    pdir = REPO / a.packet_dir
    pdir.mkdir(parents=True, exist_ok=True)
    order = sorted(chosen, key=lambda r: r["review_id"])
    write_csv(OUT / "review_key.csv", ["review_id", "set", "tag", "id", "tier", "sample", "pilot", "item_type", "cat"], order)
    blank = [{"review_id": r["review_id"], "item_type": r["item_type"]} for r in order]
    for who in "AB":
        write_csv(OUT / f"reviewer_{who}.csv", ANN_COLS, blank)
        write_csv(OUT / f"pilot_{who}.csv", ANN_COLS, [b for b in blank if b["review_id"] in pids])
    write_packet(pdir / "packet.md", chosen, tests, "人工审核材料（正式）")
    write_packet(pdir / "pilot.md", pil, tests, "人工审核材料（试审 10 条，不计入正式统计）")
    rec = {
        "seed_tier2_and_order": SEED, "seed_pilot": PILOT_SEED, "tier2_sample_per_set": T2_SAMPLE,
        "order_rule": "按 (样本集, 标签, 题号) 排序，random.Random(2026).shuffle 打乱，依次编号 R001 起",
        "candidates": {f"{s}/tier{t}": n for (s, t), n in
                       sorted(Counter((r["set"], r["tier"]) for r in all_rows).items())},
        "reviewed": {f"{s}/tier{t}": n for (s, t), n in
                     sorted(Counter((r["set"], r["tier"]) for r in chosen).items())},
        "total_candidates": len(all_rows), "total_reviewed": len(chosen), "pilot_ids": sorted(pids),
        "sha256": {p: sha(OUT / p) for p in ("review_key.csv", "reviewer_A.csv", "reviewer_B.csv",
                                             "pilot_A.csv", "pilot_B.csv")}
        | {f"packet/{p}": sha(pdir / p) for p in ("packet.md", "pilot.md")}
        | {f"input/{name}/{k}": sha(path(p, a.ext_dir)) for name, ps in SETS.items()
           for k, p in zip(("items", "diag"), ps[:2])},
    }
    (OUT / "freeze.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: rec[k] for k in ("candidates", "reviewed", "total_candidates", "total_reviewed", "pilot_ids")},
                     ensure_ascii=False, indent=1))
    return 0


# ---------------------------------------------------------------- stats

def read_ann(p: Path) -> dict:
    return {r["review_id"]: r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}


def kappa(a: list[str], b: list[str], levels: list[str]) -> tuple[float, float | None]:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[l] * cb[l] for l in levels) / n ** 2
    return po, (None if pe >= 1 else (po - pe) / (1 - pe))


def agreement(rows: list[dict], A: dict, B: dict, dim: str, label: str) -> None:
    ids = [r["review_id"] for r in rows if A[r["review_id"]][dim] and B[r["review_id"]][dim]]
    if not ids:
        return
    lv = LEVELS[dim]
    a, b = [A[i][dim] for i in ids], [B[i][dim] for i in ids]
    bad = sorted({x for x in a + b if x not in lv})
    if bad:
        sys.exit(f"{dim} 出现未定义的标签：{bad}")
    po, k = kappa(a, b, lv)
    ks = "不可定义（两人标签全落在同一类）" if k is None else f"{k:.3f}"
    print(f"\n**{label} · {dim}**：n = {len(ids)}，原始一致率 {po:.3f}，Cohen's κ = {ks}\n")
    print("| A \\ B | " + " | ".join(lv) + " | A 合计 |")
    print("|" + "---|" * (len(lv) + 2))
    for x in lv:
        row = [sum(1 for p, q in zip(a, b) if p == x and q == y) for y in lv]
        print(f"| {x} | " + " | ".join(map(str, row)) + f" | {sum(row)} |")
    print("| B 合计 | " + " | ".join(str(b.count(y)) for y in lv) + f" | {len(ids)} |")


def cmd_stats(a) -> int:
    key = {r["review_id"]: r for r in csv.DictReader(open(OUT / "review_key.csv", encoding="utf-8-sig"))}
    A, B = read_ann(OUT / "reviewer_A.csv"), read_ann(OUT / "reviewer_B.csv")
    done = [r for r in key.values() if A[r["review_id"]]["deletion"] and B[r["review_id"]]["deletion"]]
    print("# 人工审核一致性（协商前独立标注）\n")
    print(f"由 `scripts/bench/review.py stats` 生成。两人都已完成的条目：{len(done)}/{len(key)}。"
          "κ 按维度分别计算；类别高度不均衡时 κ 可能偏低或不可定义，须结合原始一致率与混淆矩阵阅读。")
    for name in SETS:
        for t in ("1", "2"):
            rows = [r for r in done if r["set"] == name and r["tier"] == t]
            if rows:
                agreement(rows, A, B, "deletion", f"{name} / Tier {t}")
                agreement([r for r in rows if r["item_type"] == "recovered"], A, B, "mechanism", f"{name} / Tier {t}")
                agreement([r for r in rows if r["item_type"] == "E6"], A, B, "e6_origin", f"{name} / Tier {t}")
                agreement([r for r in rows if r["item_type"] in ("E6", "E8")], A, B, "final_cat", f"{name} / Tier {t}")
    if a.consensus and Path(a.consensus).exists():
        C = read_ann(Path(a.consensus))
        print("\n## 共识标签与升级判断（PROTOCOL.md §4）\n")
        for name in SETS:
            for t in ("1", "2"):
                rows = [r for r in key.values() if r["set"] == name and r["tier"] == t and r["review_id"] in C]
                if not rows:
                    continue
                dl = Counter(C[r["review_id"]]["deletion"] for r in rows)
                mc = Counter(C[r["review_id"]]["mechanism"] for r in rows if r["item_type"] == "recovered")
                print(f"- {name} / Tier {t}（{len(rows)} 条）：删除 {dict(dl)}；恢复机制 {dict(mc)}")
                if t == "2":
                    esc = dl["N"] + dl["?"] + mc["other"] + mc["uncertain"]
                    print(f"  - 自动可判的升级条件：{'**触发**，该集 Tier 2 改为全量审核' if esc else '未触发'}"
                          "（系统性缺陷与影响反转结论的情形须人工判断）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("freeze")
    p.add_argument("--ext-dir", required=True, help="公开归档 audit_items/audit_diag 所在目录（仓库外）")
    p.add_argument("--packet-dir", required=True)
    p = sub.add_parser("stats")
    p.add_argument("--consensus")
    a = ap.parse_args()
    return {"freeze": cmd_freeze, "stats": cmd_stats}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

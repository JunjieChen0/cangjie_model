#!/usr/bin/env python3
"""A/B 训练集数据漏斗（导师意见 §7.1）：从 4 个候选池逐阶段追踪候选与任务的去向。

  python scripts/synth/ab_funnel.py > results/analysis/ab_funnel.md

口径与 build_ab_groups.py --mode policy、split_ab.py 完全相同（直接复用 load_tasks 与同一去重键），
输入顺序与 results/analysis/ab_rebuild.md 相同（顺序影响「先出现者保留」）。
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "synth"))
from build_ab_groups import PROMPT_TEMPLATE, load_tasks  # noqa: E402

# 任务键用 task_hash：task_id 在 4 个池之间重复编号（4,790 条记录只有 1,199 个不同 task_id）。

INPUTS = ["results/synth/indep_s111.jsonl", "results/synth/indep_s222.jsonl",
          "results/synth/indep_s333.jsonl", "results/synth/aliyun/indep_aliyun.jsonl"]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows_of(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def pct(xs: list[int], qs=(0.5, 0.9, 0.99)) -> str:
    xs = sorted(xs)
    return " / ".join(str(xs[int(q * (len(xs) - 1))]) for q in qs) + f" / max {xs[-1]}"


def raw_counts() -> tuple[int, int]:
    n_task = n_cand = 0
    for p in INPUTS:
        for r in rows_of(ROOT / p):
            n_task += 1
            n_cand += len(r.get("candidates", []))
    return n_task, n_cand


def dedup_pools(tasks: list[dict]) -> dict:
    """复现 build_policy 的全局 code_hash 去重，同时记录每个被剔除候选的原因。"""
    seen = {"A": {}, "B": {}}
    pool = {"A": [], "B": []}
    drop = {"A": Counter(), "B": Counter()}
    for r in tasks:
        for c in r.get("candidates", []):
            h = c.get("code_hash")
            for g, ok in (("A", c["compile_ok"]), ("B", c["behavior_ok"])):
                if not ok:
                    continue
                if not h:
                    drop[g]["缺少 code_hash"] += 1
                elif h in seen[g]:
                    same = seen[g][h] == r["task_hash"]
                    drop[g]["code_hash 重复（同一任务）" if same else "code_hash 重复（先出现于其他任务）"] += 1
                else:
                    seen[g][h] = r["task_hash"]
                    pool[g].append(r["task_hash"])
    return {"pool": pool, "drop": drop}


def common_stages(tasks: list[dict]) -> tuple[set, set]:
    n_task_raw, n_cand_raw = raw_counts()
    cands = [c for r in tasks for c in r.get("candidates", [])]
    t_comp = {r["task_hash"] for r in tasks if any(c["compile_ok"] for c in r.get("candidates", []))}
    t_beh = {r["task_hash"] for r in tasks if any(c["behavior_ok"] for c in r.get("candidates", []))}
    print("## 输入文件\n\n| 文件 | SHA-256 |\n|---|---|")
    for p in INPUTS:
        print(f"| `{p}` | `{sha(ROOT / p)}` |")
    print("\n## 共同阶段\n")
    print("| 阶段 | 规则 | 任务 | 候选 |\n|---|---|---|---|")
    print(f"| S0 原始 | 4 个池按上表顺序拼接 | {n_task_raw:,} | {n_cand_raw:,} |")
    print(f"| S1 任务去重 | 键 `task_hash`，保留先出现者，其候选一并保留 | {len(tasks):,} | {len(cands):,} |")
    print(f"| S2a 可编译 | `compile_ok` | {len(t_comp):,}（≥1 个可编译候选） | {sum(c['compile_ok'] for c in cands):,} |")
    print(f"| S2b 输出一致 | `behavior_ok`（编译、成功退出、stdout 与目标一致） | {len(t_beh):,}（≥1 个一致候选） | "
          f"{sum(c['behavior_ok'] for c in cands):,} |")
    print(f"\nS1 剔除：{n_task_raw - len(tasks):,} 个重复任务记录（连同其 {n_cand_raw - len(cands):,} 个候选）。")
    return t_comp, t_beh


def recipe(g: str, src: str, data_dir: str, t_elig: set, dp: dict, instr2hash: dict) -> None:
    pool_ids = dp["pool"][g]
    main_rows = [{**r, "task_hash": instr2hash[r["instruction"]]}
                 for r in rows_of(ROOT / "data" / "ab_main" / f"{src}.jsonl")]
    key = {(r["instruction"], r["output"]): r["task_hash"] for r in main_rows}
    tr = rows_of(ROOT / "data" / data_dir / "sft" / "sft_train.jsonl")
    ev = rows_of(ROOT / "data" / data_dir / "sft" / "sft_eval.jsonl")
    t_tr = [key[(r["instruction"], r["output"])] for r in tr]
    t_ev = [key[(r["instruction"], r["output"])] for r in ev]
    pool_t, main_t = set(pool_ids), {r["task_hash"] for r in main_rows}
    lost_dedup, lost_ds = t_elig - pool_t, pool_t - main_t
    ev_only, overlap = set(t_ev) - set(t_tr), set(t_ev) & set(t_tr)
    print(f"\n## 配方 {g}\n")
    print("| 阶段 | 规则 | 任务 | 行 | 剔除行 | 剔除任务 |\n|---|---|---|---|---|---|")
    print(f"| S3 候选去重 | 键 `code_hash`，跨任务全局去重，保留先出现者 | {len(pool_t):,} | {len(pool_ids):,} | "
          f"{sum(dp['drop'][g].values()):,} | {len(lost_dedup):,} |")
    if g == "A":
        print(f"| S4 token 配平 | 随机剔除 A 行，直到 instruction+output token 与 B 相差 ≤2%（种子 49） | {len(main_t):,} | "
              f"{len(main_rows):,} | {len(pool_ids) - len(main_rows):,} | {len(lost_ds):,} |")
    else:
        print(f"| S4 token 配平 | B 为基准，不剔除 | {len(main_t):,} | {len(main_rows):,} | 0 | 0 |")
    print(f"| S5 训练集 | `split_ab.py`：Random(42) 打乱行，第 83 行起 | {len(set(t_tr)):,} | {len(tr):,} | — | — |")
    print(f"| S5 留出集 | 前 82 行（行级划分） | {len(set(t_ev)):,} | {len(ev):,} | — | {len(ev_only):,}（只在留出集） |")
    print("\nS3 剔除原因（行）：" + "；".join(f"{k} {v:,}" for k, v in dp["drop"][g].most_common()))
    print(f"\n任务去向：可入选任务 {len(t_elig):,} → 去重后仍有候选 {len(pool_t):,}"
          f"（{len(lost_dedup):,} 个任务的全部候选都与先出现的代码重复）"
          + (f" → 配平后 {len(main_t):,}" if g == "A" else "")
          + f" → 训练集 {len(set(t_tr)):,} + 只在留出集 {len(ev_only):,}。")
    print(f"\n留出集与训练集的任务级重叠：留出集 {len(set(t_ev))} 个任务中 {len(overlap)} 个也出现在训练集"
          f"（{sum(t in overlap for t in t_ev)} / {len(ev)} 行）。")
    per_task = Counter(t_tr)
    print(f"\n训练集每任务行数：均值 {len(tr) / len(per_task):.2f}；"
          + "，".join(f"{k} 行 {v} 个任务" for k, v in sorted(Counter(per_task.values()).items())))
    print(f"\n训练集 output 字符数（P50 / P90 / P99）：{pct([len(r['output']) for r in tr])}")
    print(f"\n文件 SHA-256：`ab_main/{src}.jsonl` `{sha(ROOT / 'data' / 'ab_main' / f'{src}.jsonl')}`；"
          f"`{data_dir}/sft/sft_train.jsonl` `{sha(ROOT / 'data' / data_dir / 'sft' / 'sft_train.jsonl')}`；"
          f"`{data_dir}/sft/sft_eval.jsonl` `{sha(ROOT / 'data' / data_dir / 'sft' / 'sft_eval.jsonl')}`")


def main() -> int:
    tasks = load_tasks([str(ROOT / p) for p in INPUTS])
    print("# A/B 训练集数据漏斗\n")
    print("由 `scripts/synth/ab_funnel.py` 生成。去重与筛选口径与 `build_ab_groups.py --mode policy`、`split_ab.py` 相同。\n")
    t_comp, t_beh = common_stages(tasks)
    dp = dedup_pools(tasks)
    instr2hash = {PROMPT_TEMPLATE.format(task=r["instruction"]): r["task_hash"] for r in tasks}
    if len(instr2hash) != len(tasks):
        sys.exit("任务文本与 task_hash 不是一一对应")
    recipe("A", "sft_Apolicy", "ab_a", t_comp, dp, instr2hash)
    recipe("B", "sft_Bpolicy", "ab_b", t_beh, dp, instr2hash)
    a = {instr2hash[r["instruction"]] for r in rows_of(ROOT / "data" / "ab_a" / "sft" / "sft_train.jsonl")}
    b = {instr2hash[r["instruction"]] for r in rows_of(ROOT / "data" / "ab_b" / "sft" / "sft_train.jsonl")}
    print(f"\n## A/B 训练集任务重叠\n\n共享 {len(a & b):,} 个任务；只在 A {len(a - b):,}；只在 B {len(b - a):,}。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

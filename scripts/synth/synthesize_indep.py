#!/usr/bin/env python3
"""编译器在环的仓颉指令数据合成 —— 两阶段，候选相互独立。

为什么不用「一次调用写 K 个实现」：
同一调用里的多个实现共享同一套推理链，高度相关 —— 只要能编译基本都会产生
同样的正确输出。实测这种数据里「能编译但行为错」的候选只占极小比例
（1354 任务里只有 28 个任务有），导致「行为筛选」和「编译筛选」几乎等价，
主实验测不出差异。

本脚本拆成两阶段：
  阶段 1  一次调用产出 N 个任务 + 各自的预期输出（不含代码）
  阶段 2  独立调用 K 次，每次为这 N 个任务各写 1 个实现

同一个任务的 K 个实现来自 K 次独立采样，彼此不共享推理链，
因此会自然出现「能编译但逻辑错」的候选 —— 这正是主实验需要的区分度。

输出格式与 synthesize_k.py 相同（按任务组织），可直接喂给 build_ab_groups.py。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ark_client  # noqa: E402

IS_WIN = sys.platform.startswith("win")
EXE = "main.exe" if IS_WIN else "main"
DIGITS = re.compile(r"\d+")

STAGE1 = """你是仓颉（Cangjie）编程语言专家。下面是官方标准库 API 文档：

<doc>
{doc}
</doc>

请设计 {n} 个**不同**的编程任务，每个任务给出程序运行后打印的确切内容。

严格按下面的格式输出，不要写代码：

任务1：<一句话描述要做什么，不要提及具体 API 名称>
预期输出1：<程序运行后打印的确切内容>
任务2：<一句话描述>
预期输出2：<内容>
（依此类推，共 {n} 个）

要求：
- 预期输出必须是确定的：不要用时间、随机数、进程 ID、内存地址
- 预期输出不要加代码围栏
- {n} 个任务在用法和难度上要明显不同
"""

STAGE2 = """你是仓颉（Cangjie）编程语言专家。下面是官方标准库 API 文档：

<doc>
{doc}
</doc>

请为下面 {n} 个任务**各写 1 个**完整实现。

{tasks}

严格按下面的格式输出：

实现1：
```cangjie
<任务1 的完整代码>
```
实现2：
```cangjie
<任务2 的完整代码>
```
（依此类推，共 {n} 个）

要求：
- 每个程序必须有 main 函数
- import 语句必须正确，包名参考文档
- 每个程序的输出必须与对应任务的预期输出完全一致
"""

TASK_RE = re.compile(r"任务\s*(\d+)\s*[：:]\s*(.+?)(?=\n)")
EXPECT_RE = re.compile(r"预期输出\s*(\d+)\s*[：:]\s*(.+?)(?=\n\s*(?:任务|预期输出)\s*\d|\n\s*```|$)",
                       re.DOTALL)
FENCE_RE = re.compile(r"```(?:cangjie|cj)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def decode(b: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def normalize(s: str) -> str:
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in s.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def clean_expected(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        nl = s.find("\n")
        if nl == -1:
            return ""
        s = s[nl + 1:]
    i = s.find("```")
    if i != -1:
        s = s[:i]
    return s.strip()


def code_hash(code: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", code).strip().encode()).hexdigest()


def load_index(path: str) -> dict[str, list[dict]]:
    by_pkg: dict[str, list[dict]] = defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                by_pkg[r["package"]].append(r)
    return dict(by_pkg)


def build_doc(symbols: list[dict], max_chars: int) -> str:
    parts = []
    for s in symbols:
        head = f"package {s['package']} | {s['kind']} {s['symbol']}"
        if s.get("signature"):
            head += f"\n{s['signature']}"
        if s.get("doc"):
            head += f"\n功能：{s['doc']}"
        if s.get("example"):
            head += f"\n示例：\n{s['example']}"
        parts.append(head)
    doc = "\n\n---\n\n".join(parts)
    return doc[:max_chars] + "\n...(文档已截断)" if len(doc) > max_chars else doc


def parse_stage1(text: str) -> list[dict]:
    tasks = {int(m.group(1)): re.sub(r"\s+", " ", m.group(2)).strip()
             for m in TASK_RE.finditer(text)}
    exps = {int(m.group(1)): clean_expected(m.group(2))
            for m in EXPECT_RE.finditer(text)}
    out = []
    for i in sorted(tasks):
        if tasks[i] and exps.get(i):
            out.append({"idx": i, "task": tasks[i], "expected": exps[i]})
    return out


def parse_stage2(text: str, n: int) -> list[str]:
    codes = [c.strip() for c in FENCE_RE.findall(text) if "main(" in c]
    return codes[:n]


def stdx_libs(code: str) -> list[str]:
    seen = []
    for m in re.finditer(r"import\s+(stdx(?:\.[A-Za-z0-9_]+)+)", code):
        p = m.group(1).rstrip(".")
        if p not in seen:
            seen.append(p)
    return seen


def run_one(code: str, cjc: str, stdx_dir: str | None,
            compile_timeout: int, run_timeout: int) -> dict:
    work = Path(tempfile.mkdtemp(prefix="cji_"))
    try:
        src = work / "main.cj"
        exe = work / EXE
        src.write_text(code, encoding="utf-8")

        cmd = [cjc, str(src), "-o", str(exe)]
        libs = stdx_libs(code) if stdx_dir else []
        if stdx_dir and libs:
            cmd += ["--import-path", stdx_dir,
                    "--link-options", f"-L{stdx_dir} " + " ".join(f"-l{l}" for l in libs)]

        env = dict(os.environ)
        if stdx_dir:
            key = "PATH" if IS_WIN else "LD_LIBRARY_PATH"
            env[key] = stdx_dir + os.pathsep + env.get(key, "")

        try:
            p = subprocess.run(cmd, cwd=str(work), capture_output=True,
                               timeout=compile_timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"compile_ok": False, "ran": False, "exit0": False,
                    "actual_stdout": "", "err": "compile_timeout"}
        if p.returncode != 0 or not exe.exists():
            return {"compile_ok": False, "ran": False, "exit0": False,
                    "actual_stdout": "", "err": decode(p.stderr or p.stdout)[:300]}

        try:
            r = subprocess.run([str(exe)], cwd=str(work), capture_output=True,
                               timeout=run_timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"compile_ok": True, "ran": False, "exit0": False,
                    "actual_stdout": "", "err": "run_timeout"}

        return {"compile_ok": True, "ran": True, "exit0": r.returncode == 0,
                "actual_stdout": normalize(decode(r.stdout)), "err": ""}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def behavior_match(got: str, want: str) -> bool:
    if not want:
        return False
    return got == want or DIGITS.sub("<N>", got) == DIGITS.sub("<N>", want)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", default=None)
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("--n-tasks", type=int, default=3, help="每次调用产出几个任务")
    ap.add_argument("--k", type=int, default=4, help="每任务独立生成几个实现")
    ap.add_argument("--symbols-per-call", type=int, default=3)
    ap.add_argument("--doc-chars", type=int, default=3000)
    ap.add_argument("--temp-stage1", type=float, default=0.8)
    ap.add_argument("--temp-stage2", type=float, default=1.0)
    ap.add_argument("--compile-timeout", type=int, default=90)
    ap.add_argument("--run-timeout", type=int, default=15)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    import random
    rnd = random.Random(args.seed)

    by_pkg = load_index(args.index)
    pkgs = sorted(by_pkg)
    if not pkgs:
        print("索引为空", file=sys.stderr)
        return 1
    log(f"索引: {len(pkgs)} 个包，{sum(len(v) for v in by_pkg.values())} 个符号")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    n_task = 0
    if out_path.exists():
        with out_path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    seen.add(r.get("task_hash", ""))
                    n_task += 1
        log(f"续跑：已有 {n_task} 个任务")

    stats = defaultdict(int)
    t0 = time.time()
    with out_path.open("a", encoding="utf-8") as fout:
        for rnd_i in range(1, args.rounds + 1):
            pkg = rnd.choice(pkgs)
            syms = by_pkg[pkg]
            picked = rnd.sample(syms, min(args.symbols_per_call, len(syms)))
            doc = build_doc(picked, args.doc_chars)

            # ---- 阶段 1：任务 + 预期输出 ----
            try:
                r1 = ark_client.chat(
                    [{"role": "user", "content": STAGE1.format(
                        doc=doc, n=args.n_tasks)}],
                    temperature=args.temp_stage1, max_tokens=2048,
                )
                t1 = ark_client.extract_text(r1)
            except ark_client.ArkError as e:
                stats["api_error"] += 1
                log(f"阶段1 API 错误: {str(e)[:150]}")
                continue

            stats["calls"] += 1
            u = r1.get("usage", {})
            stats["prompt_tokens"] += u.get("prompt_tokens", 0)
            stats["completion_tokens"] += u.get("completion_tokens", 0)

            tasks = parse_stage1(t1)
            if not tasks:
                stats["stage1_parse_fail"] += 1
                continue
            tasks = [t for t in tasks
                     if hashlib.sha256(re.sub(r"\s+", " ", t["task"]).strip().encode()
                                       ).hexdigest() not in seen]
            if not tasks:
                stats["dup_task"] += 1
                continue

            tasks_block = "\n".join(
                f"任务{t['idx']}：{t['task']}\n预期输出{t['idx']}：{t['expected']}"
                for t in tasks
            )

            # ---- 阶段 2：K 次独立生成 ----
            per_task: dict[int, list[dict]] = {t["idx"]: [] for t in tasks}
            for k_i in range(args.k):
                try:
                    r2 = ark_client.chat(
                        [{"role": "user", "content": STAGE2.format(
                            doc=doc, n=len(tasks), tasks=tasks_block)}],
                        temperature=args.temp_stage2, max_tokens=4096,
                    )
                    t2 = ark_client.extract_text(r2)
                except ark_client.ArkError:
                    stats["api_error"] += 1
                    continue

                stats["calls"] += 1
                u2 = r2.get("usage", {})
                stats["prompt_tokens"] += u2.get("prompt_tokens", 0)
                stats["completion_tokens"] += u2.get("completion_tokens", 0)

                codes = parse_stage2(t2, len(tasks))
                for t, code in zip(tasks, codes):
                    per_task[t["idx"]].append(code)

            # ---- 验证 ----
            for t in tasks:
                cands = []
                for code in per_task[t["idx"]]:
                    h = code_hash(code)
                    res = run_one(code, args.cjc, args.stdx_dir,
                                  args.compile_timeout, args.run_timeout)
                    ok = bool(res["ran"] and res["exit0"]
                              and behavior_match(res["actual_stdout"], t["expected"]))
                    cands.append({
                        "code": code, "code_hash": h,
                        "compile_ok": res["compile_ok"], "ran": res["ran"],
                        "exit0": res["exit0"], "actual_stdout": res["actual_stdout"],
                        "behavior_ok": ok, "err": res["err"],
                    })
                    stats["candidates"] += 1
                    if res["compile_ok"]:
                        stats["compile_ok"] += 1
                    if ok:
                        stats["behavior_ok"] += 1

                if not cands:
                    continue
                n_task += 1
                th = hashlib.sha256(
                    re.sub(r"\s+", " ", t["task"]).strip().encode()).hexdigest()
                seen.add(th)

                if any(c["compile_ok"] for c in cands):
                    stats["task_has_compile"] += 1
                if any(c["behavior_ok"] for c in cands):
                    stats["task_has_behavior"] += 1
                # 主实验关键：同时存在「行为对」和「能编译但行为错」的任务
                if (any(c["behavior_ok"] for c in cands)
                        and any(c["compile_ok"] and not c["behavior_ok"] for c in cands)):
                    stats["task_discriminative"] += 1

                fout.write(json.dumps({
                    "task_id": f"t-{n_task:06d}",
                    "task_hash": th,
                    "instruction": t["task"],
                    "expected_stdout": normalize(t["expected"]),
                    "package": pkg,
                    "symbols": [s["symbol"] for s in picked],
                    "candidates": cands,
                    "model": r1.get("model", ""),
                }, ensure_ascii=False) + "\n")
            fout.flush()

            if rnd_i % 10 == 0:
                el = time.time() - t0
                log(f"轮次 {rnd_i}/{args.rounds}  任务 {n_task}  "
                    f"有编译 {stats['task_has_compile']}  "
                    f"有行为 {stats['task_has_behavior']}  "
                    f"**有区分度 {stats['task_discriminative']}**  {el/60:.1f}min")

    el = time.time() - t0
    log(f"=== 完成 {el/60:.1f} 分钟 ===")
    for k in sorted(stats):
        log(f"  {k:22s} {stats[k]}")
    cand = max(1, stats["candidates"])
    log(f"候选编译率: {100*stats['compile_ok']/cand:.1f}%  "
        f"行为一致率: {100*stats['behavior_ok']/cand:.1f}%")
    tk = max(1, n_task)
    log(f"每任务: 有编译 {stats['task_has_compile']/tk:.2f}  "
        f"有行为 {stats['task_has_behavior']/tk:.2f}  "
        f"**有区分度 {stats['task_discriminative']/tk:.2f}**")
    return 0


if __name__ == "__main__":
    sys.exit(main())

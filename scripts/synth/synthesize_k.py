#!/usr/bin/env python3
"""编译器在环的仓颉指令数据合成 —— 每任务 K 个候选。

为什么需要 K 个候选：
主实验要比较「只筛编译错误」和「还要求通过行为测试」两种准入规则。为了让两组
使用同一批题目，必须为每个任务保留多个候选，这样两组才能从同一任务里分别挑
「能编译的」和「行为正确的」答案。

输出按任务组织（不是按样本）：
  task_id, instruction, expected_stdout, package, symbols,
  candidates[]: {code, code_hash, compile_ok, ran, exit0, actual_stdout, behavior_ok}

分组与 token 配平由 build_ab_groups.py 完成。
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

TASK_RE = re.compile(r"任务\s*[：:]\s*(.+?)(?=\n)")
EXPECT_RE = re.compile(
    r"预期输出\s*[：:]\s*(.+?)(?=\n\s*实现\s*\d|\n\s*```|$)", re.DOTALL
)
FENCE_RE = re.compile(r"```(?:cangjie|cj)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
TEXT_FENCE_RE = re.compile(r"```(?:text|plaintext)\s*\n(.*?)```", re.DOTALL)

PROMPT = """你是仓颉（Cangjie）编程语言专家。下面是官方标准库 API 文档：

<doc>
{doc}
</doc>

请设计 1 个编程任务，并给出 {k} 个**不同**的实现。

严格按下面的格式输出：

任务：<一句话描述要做什么，不要提及具体 API 名称>
预期输出：<程序运行后打印的确切内容，写在单独一行，不要加代码围栏>
实现1：
```cangjie
<完整代码>
```
实现2：
```cangjie
<完整代码>
```
（依此类推，共 {k} 个）

要求：
- 每个程序必须有 main 函数
- import 语句必须正确，包名参考文档
- {k} 个实现都要完成同一个任务，但写法必须不同（不同的变量名、控制流、API 组合）
- 所有实现打印的内容必须与预期输出完全一致
- 输出必须是确定的：不要用时间、随机数、进程 ID、内存地址
"""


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


def clean_expected(s: str) -> str:
    """教师常把预期输出包在 ```text 围栏里，而 EXPECT_RE 的前瞻是「下一个 ```」，
    于是开头的围栏会被吃进结果。必须显式剥掉。"""
    s = s.strip()
    if s.startswith("```"):
        nl = s.find("\n")
        if nl == -1:
            return ""
        s = s[nl + 1:]
    idx = s.find("```")
    if idx != -1:
        s = s[:idx]
    return s.strip()


def parse_response(text: str) -> dict | None:
    tm = TASK_RE.search(text)
    if not tm:
        return None
    task = re.sub(r"\s+", " ", tm.group(1)).strip()

    em = EXPECT_RE.search(text)
    expected = clean_expected(em.group(1)) if em else ""
    if not expected:
        tf = TEXT_FENCE_RE.search(text)
        if tf:
            expected = tf.group(1).strip()

    codes = [c.strip() for c in FENCE_RE.findall(text) if "main(" in c]
    if not codes:
        return None
    return {"task": task, "expected": expected, "codes": codes}


def stdx_libs(code: str) -> list[str]:
    seen = []
    for m in re.finditer(r"import\s+(stdx(?:\.[A-Za-z0-9_]+)+)", code):
        p = m.group(1).rstrip(".")
        if p not in seen:
            seen.append(p)
    return seen


def run_one(code: str, cjc: str, stdx_dir: str | None,
            compile_timeout: int, run_timeout: int) -> dict:
    work = Path(tempfile.mkdtemp(prefix="cjk_"))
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
    if got == want:
        return True
    # 数字差异视为通过（时间/计数等轻微浮动）
    return DIGITS.sub("<N>", got) == DIGITS.sub("<N>", want)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", default=None)
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("--k", type=int, default=4, help="每任务候选数")
    ap.add_argument("--symbols-per-call", type=int, default=3)
    ap.add_argument("--doc-chars", type=int, default=3000)
    ap.add_argument("--temperature", type=float, default=0.9)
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

    seen_tasks: set[str] = set()
    n_task = 0
    if out_path.exists():
        with out_path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    seen_tasks.add(r.get("task_hash", ""))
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

            try:
                resp = ark_client.chat(
                    [{"role": "user", "content": PROMPT.format(doc=doc, k=args.k)}],
                    temperature=args.temperature, max_tokens=8192,
                )
                text = ark_client.extract_text(resp)
            except ark_client.ArkError as e:
                stats["api_error"] += 1
                log(f"API 错误: {str(e)[:200]}")
                continue

            stats["calls"] += 1
            u = resp.get("usage", {})
            stats["prompt_tokens"] += u.get("prompt_tokens", 0)
            stats["completion_tokens"] += u.get("completion_tokens", 0)

            parsed = parse_response(text)
            if not parsed:
                stats["parse_fail"] += 1
                continue

            th = hashlib.sha256(
                re.sub(r"\s+", " ", parsed["task"]).strip().encode()
            ).hexdigest()
            if th in seen_tasks:
                stats["dup_task"] += 1
                continue
            seen_tasks.add(th)

            want = normalize(parsed["expected"])
            cands = []
            for code in parsed["codes"]:
                h = code_hash(code)
                res = run_one(code, args.cjc, args.stdx_dir,
                              args.compile_timeout, args.run_timeout)
                ok_behavior = bool(res["ran"] and res["exit0"]
                                   and behavior_match(res["actual_stdout"], want))
                cands.append({
                    "code": code,
                    "code_hash": h,
                    "compile_ok": res["compile_ok"],
                    "ran": res["ran"],
                    "exit0": res["exit0"],
                    "actual_stdout": res["actual_stdout"],
                    "behavior_ok": ok_behavior,
                    "err": res["err"],
                })
                stats["candidates"] += 1
                if res["compile_ok"]:
                    stats["compile_ok"] += 1
                if ok_behavior:
                    stats["behavior_ok"] += 1

            n_task += 1
            any_compile = any(c["compile_ok"] for c in cands)
            any_behavior = any(c["behavior_ok"] for c in cands)
            if any_compile:
                stats["task_has_compile"] += 1
            if any_behavior:
                stats["task_has_behavior"] += 1

            fout.write(json.dumps({
                "task_id": f"t-{n_task:06d}",
                "task_hash": th,
                "instruction": parsed["task"],
                "expected_stdout": want,
                "package": pkg,
                "symbols": [s["symbol"] for s in picked],
                "candidates": cands,
                "model": resp.get("model", ""),
            }, ensure_ascii=False) + "\n")
            fout.flush()

            if rnd_i % 10 == 0:
                el = time.time() - t0
                log(f"轮次 {rnd_i}/{args.rounds}  任务 {n_task}  "
                    f"有编译候选 {stats['task_has_compile']}  "
                    f"有行为候选 {stats['task_has_behavior']}  "
                    f"{el/60:.1f}min")

    el = time.time() - t0
    log(f"=== 完成 {el/60:.1f} 分钟 ===")
    for k in sorted(stats):
        log(f"  {k:22s} {stats[k]}")
    cand = max(1, stats["candidates"])
    log(f"候选编译率: {100*stats['compile_ok']/cand:.1f}%  "
        f"行为一致率: {100*stats['behavior_ok']/cand:.1f}%")
    tk = max(1, stats["calls"])
    log(f"每任务平均: 编译候选 {stats['task_has_compile']/tk:.2f}  "
        f"行为候选 {stats['task_has_behavior']/tk:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

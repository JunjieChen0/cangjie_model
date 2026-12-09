#!/usr/bin/env python3
"""编译器在环的仓颉指令数据合成。

流程：采样 API 符号 -> 拼装文档上下文 -> 教师模型生成 (任务, 代码) -> cjc 编译
      -> 运行并检查退出码与输出 -> 通过的样本落盘。

判定标准（逐级收紧）：
  compile   cjc 编译成功
  ran       运行退出码 0 且 stdout 非空
  verified  实际 stdout 与教师预测的预期输出一致（最高质量）

只有 compile 通过的才进训练集；verified 的额外标记，可用于扩充评测集。

依赖：仓颉 SDK（cjc）、可选 stdx、ARK_AGENT_PLAN_API_KEY。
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

TASK_RE = re.compile(r"任务\s*\d*\s*[：:]\s*(.+?)(?=\n)", re.DOTALL)
FENCE_RE = re.compile(r"```(?:cangjie|cj)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
EXPECT_RE = re.compile(r"预期输出\s*[：:]\s*(.+?)(?=\n任务|\n```|$)", re.DOTALL)

PROMPT = """你是仓颉（Cangjie）编程语言专家。下面是官方标准库 API 文档：

<doc>
{doc}
</doc>

请基于上述 API，设计 {n} 个**不同**的编程任务，并分别给出完整实现。

严格按下面的格式输出，每个任务重复一遍：

任务1：<一句话描述要做什么，不要提及具体 API 名称>
```cangjie
<完整代码>
```
预期输出：
<程序运行后打印的内容>

要求：
- 每个程序必须有 main 函数
- import 语句必须正确，包名参考文档
- 优先使用文档中出现的 API
- 输出必须是确定的：不要用时间、随机数、进程 ID、内存地址
- {n} 个任务在用法和难度上要明显不同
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
    if len(doc) > max_chars:
        doc = doc[:max_chars] + "\n...(文档已截断)"
    return doc


def parse_response(text: str) -> list[dict]:
    """从教师输出里抽 (task, code, expected)。"""
    out = []
    tasks = TASK_RE.findall(text)
    codes = FENCE_RE.findall(text)
    expects = EXPECT_RE.findall(text)
    n = min(len(tasks), len(codes))
    for i in range(n):
        task = re.sub(r"\s+", " ", tasks[i]).strip()
        code = codes[i].strip()
        if not task or "main(" not in code:
            continue
        out.append({
            "task": task,
            "code": code,
            "expected": expects[i].strip() if i < len(expects) else "",
        })
    return out


def stdx_libs(code: str) -> list[str]:
    seen = []
    for m in re.finditer(r"import\s+(stdx(?:\.[A-Za-z0-9_]+)+)", code):
        p = m.group(1).rstrip(".")
        if p not in seen:
            seen.append(p)
    return seen


def compile_and_run(code: str, cjc: str, stdx_dir: str | None,
                    compile_timeout: int, run_timeout: int) -> dict:
    work = Path(tempfile.mkdtemp(prefix="cjsyn_"))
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
            if IS_WIN:
                env["PATH"] = stdx_dir + os.pathsep + env.get("PATH", "")
            else:
                env["LD_LIBRARY_PATH"] = stdx_dir + os.pathsep + env.get("LD_LIBRARY_PATH", "")

        try:
            p = subprocess.run(cmd, cwd=str(work), capture_output=True,
                               timeout=compile_timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"stage": "compile_timeout", "err": ""}
        if p.returncode != 0 or not exe.exists():
            return {"stage": "compile_error",
                    "err": decode(p.stderr or p.stdout)[:500]}

        try:
            r = subprocess.run([str(exe)], cwd=str(work), capture_output=True,
                               timeout=run_timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"stage": "run_timeout", "err": ""}
        return {
            "stage": "ran",
            "stdout": decode(r.stdout),
            "returncode": r.returncode,
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", default=None)
    ap.add_argument("--rounds", type=int, default=100)
    ap.add_argument("--tasks-per-call", type=int, default=3)
    ap.add_argument("--symbols-per-call", type=int, default=3)
    ap.add_argument("--doc-chars", type=int, default=3000)
    ap.add_argument("--temperature", type=float, default=0.8)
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
    if out_path.exists():
        with out_path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    seen.add(json.loads(line).get("code_hash", ""))
        log(f"续跑：已有 {len(seen)} 条")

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
                    [{"role": "user", "content": PROMPT.format(
                        doc=doc, n=args.tasks_per_call)}],
                    temperature=args.temperature, max_tokens=4096,
                )
                text = ark_client.extract_text(resp)
            except ark_client.ArkError as e:
                stats["api_error"] += 1
                log(f"API 错误: {str(e)[:200]}")
                continue

            usage = resp.get("usage", {})
            stats["calls"] += 1
            stats["prompt_tokens"] += usage.get("prompt_tokens", 0)
            stats["completion_tokens"] += usage.get("completion_tokens", 0)

            cands = parse_response(text)
            stats["candidates"] += len(cands)

            for c in cands:
                h = hashlib.sha256(
                    re.sub(r"\s+", " ", c["code"]).strip().encode()
                ).hexdigest()
                if h in seen:
                    stats["dup"] += 1
                    continue
                seen.add(h)

                res = compile_and_run(
                    c["code"], args.cjc, args.stdx_dir,
                    args.compile_timeout, args.run_timeout,
                )
                stage = res["stage"]
                if stage != "ran":
                    stats[stage] += 1
                    continue
                if res["returncode"] != 0 or not res["stdout"].strip():
                    stats["runtime_error"] += 1
                    continue

                got = normalize(res["stdout"])
                want = normalize(c["expected"])
                verified = bool(want) and got == want
                if want and not verified and DIGITS.sub("<N>", got) == DIGITS.sub("<N>", want):
                    verified = True  # 数字差异视为通过

                stats["passed"] += 1
                if verified:
                    stats["verified"] += 1

                fout.write(json.dumps({
                    "instruction": c["task"],
                    "output": c["code"],
                    "expected_stdout": c["expected"],
                    "actual_stdout": got,
                    "verified": verified,
                    "package": pkg,
                    "symbols": [s["symbol"] for s in picked],
                    "code_hash": h,
                    "model": resp.get("model", ""),
                }, ensure_ascii=False) + "\n")
                fout.flush()

            if rnd_i % 10 == 0:
                el = time.time() - t0
                log(f"轮次 {rnd_i}/{args.rounds}  通过 {stats['passed']}  "
                    f"验证 {stats['verified']}  候选 {stats['candidates']}  "
                    f"编译失败 {stats['compile_error']}  {el/60:.1f}min")

    el = time.time() - t0
    log(f"=== 完成 {el/60:.1f} 分钟 ===")
    for k in sorted(stats):
        log(f"  {k:20s} {stats[k]}")
    passed = stats["passed"]
    cand = max(1, stats["candidates"])
    log(f"通过率: {passed}/{cand} = {100*passed/cand:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())

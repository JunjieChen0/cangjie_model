#!/usr/bin/env python3
"""CangjieBench 执行评测（HumanEval-Cangjie 164 题 + ClassEval-Cangjie 84 题）。

协议（按官方 compile.sh）：
  1. 把模型输出与测试代码拼成完整程序
       HumanEval:  output + test                    （test 是含 main() 的字符串）
       ClassEval:  output + "\\n".join(test)          （test 是函数列表，最后一条含 main()）
  2. 用固定链接参数编译（静态 stdx + 一批常用库），不做按 import 推断
  3. 运行，退出码 0 判通过（断言不抛异常）

与 eval_exec.py 的区别：这里判定的是「断言是否通过」，不是「stdout 是否相等」。
CangjieBench 的题是「实现这个函数/类」，没有唯一输出格式，所以更适合衡量实现能力。

报告两个指标：编译率 与 Pass@1。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
EXE = "main.exe" if IS_WIN else "main"

# 官方 compile.sh 固定的链接库
STDX_LIBS = [
    "stdx.encoding.json", "stdx.serialization.serialization", "stdx.net.http",
    "stdx.net.tls", "stdx.logger", "stdx.log", "stdx.encoding.url",
    "stdx.encoding.json.stream", "stdx.crypto.keys", "stdx.crypto.x509",
    "stdx.encoding.hex", "stdx.encoding.base64", "stdx.crypto.crypto",
    "stdx.crypto.digest", "stdx.compress.zlib", "stdx.compress",
]

FENCE = re.compile(r"```(?:cangjie|cj)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def decode(b: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def extract_code(text: str) -> str:
    m = FENCE.search(text)
    return m.group(1).strip() if m else text.strip()


def load_bench(path: str) -> dict:
    """id -> {test, kind}"""
    out = {}
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        kind = "classeval" if isinstance(r["test"], list) else "humaneval"
        out[r["id"]] = {"test": r["test"], "kind": kind,
                        "prompt": r.get("prompt", ""),
                        "solution": r.get("solution", "")}
    return out


def build_program(code: str, test, kind: str) -> str:
    """HumanEval 的 test 是含 main() 的字符串，直接拼。
    ClassEval 的 test 是列表，但**每一条都是自带 main() 的完整测试程序**，
    不能拼在一起（会 main 重定义冲突），必须逐条单独评测。"""
    return code + "\n" + test


def compile_and_run(program: str, workdir: Path, cjc: str, stdx_dir: str,
                    compile_timeout: int, run_timeout: int) -> dict:
    src = workdir / "main.cj"
    exe = workdir / EXE
    src.write_text(program, encoding="utf-8")

    link = f"-L{stdx_dir} " + " ".join(f"-l{l}" for l in STDX_LIBS) + " -ldl"
    cmd = [cjc, str(src), "-o", str(exe), "--import-path", stdx_dir,
           "--link-options", link]

    env = {"PATH": "/usr/bin:/bin", "HOME": str(workdir)}
    for k in ("LD_LIBRARY_PATH", "CANGJIE_HOME", "CANGJIE_PATH"):
        import os
        if os.environ.get(k):
            env[k] = os.environ[k]

    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(workdir), capture_output=True,
                           timeout=compile_timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "compile_timeout", "detail": "", "sec": time.time() - t0}
    if p.returncode != 0 or not exe.exists():
        return {"status": "compile_error",
                "detail": decode(p.stderr or p.stdout)[:800],
                "sec": time.time() - t0}

    t1 = time.time()
    try:
        r = subprocess.run([str(exe)], cwd=str(workdir), capture_output=True,
                           timeout=run_timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "run_timeout", "detail": "", "sec": time.time() - t0 + (time.time() - t1)}

    return {
        "status": "ran",
        "returncode": r.returncode,
        "stdout": decode(r.stdout)[:400],
        "stderr": decode(r.stderr)[:400],
        "sec": time.time() - t0,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", required=True, help="生成结果 JSONL，含 id 与 generated_code")
    ap.add_argument("--bench", required=True, help="CangjieBench 原始 JSONL")
    ap.add_argument("--out", default="cangjiebench_result.jsonl")
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", required=True,
                    help="静态 stdx 目录，例如 .../linux_x86_64_llvm/static/stdx")
    ap.add_argument("--compile-timeout", type=int, default=120)
    ap.add_argument("--run-timeout", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--reference", action="store_true",
                    help="用参考解代替模型输出（验证评测集本身可用）")
    args = ap.parse_args()

    bench = load_bench(args.bench)
    gens = {}
    for line in open(args.gen, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            gens[r["id"]] = r

    ids = [i for i in gens if i in bench] if not args.reference else sorted(bench)
    if args.limit:
        ids = ids[: args.limit]
    if not ids:
        print("没有可评测的条目（id 对不上？）", file=sys.stderr)
        return 1
    log(f"评测 {len(ids)} 题  {'(参考解自检)' if args.reference else ''}")

    out_path = Path(args.out)
    counts: dict[str, int] = {}
    t_all = time.time()
    with out_path.open("w", encoding="utf-8") as fout:
        for n, i in enumerate(ids, 1):
            info = bench[i]
            if args.reference:
                code = info["solution"]
            else:
                g = gens[i]
                code = g.get("generated_code") or extract_code(g.get("raw_output", ""))
            if not code.strip():
                verdict, detail, sub = "empty_code", "", []
            else:
                tests = info["test"] if info["kind"] == "classeval" else [info["test"]]
                sub = []
                verdict = "pass"
                detail = ""
                for ti, t in enumerate(tests):
                    program = build_program(code, t, info["kind"])
                    tmp = Path(tempfile.mkdtemp(prefix="cjb_"))
                    try:
                        res = compile_and_run(program, tmp, args.cjc, args.stdx_dir,
                                              args.compile_timeout, args.run_timeout)
                    finally:
                        shutil.rmtree(tmp, ignore_errors=True)
                    if res["status"] != "ran":
                        v = res["status"]
                        d = res.get("detail", "")
                    elif res["returncode"] == 0:
                        v, d = "pass", ""
                    else:
                        v = "assert_failed"
                        d = (res.get("stderr") or res.get("stdout") or "")[:300]
                    sub.append({"test_idx": ti, "verdict": v})
                    if v != "pass" and verdict == "pass":
                        verdict, detail = v, d  # 记录第一个失败

            counts[verdict] = counts.get(verdict, 0) + 1
            fout.write(json.dumps({
                "id": i, "kind": info["kind"], "verdict": verdict, "detail": detail,
                "n_tests": len(sub),
                "n_tests_passed": sum(1 for s in sub if s["verdict"] == "pass"),
                "sub": sub,
            }, ensure_ascii=False) + "\n")
            if n % 20 == 0 or n == len(ids):
                log(f"  {n}/{len(ids)}  {counts}")

    total = len(ids)
    passed = counts.get("pass", 0)
    compiled = passed + counts.get("assert_failed", 0)
    log(f"=== 完成 {total} 题，{time.time()-t_all:.0f}s ===")
    for k in sorted(counts):
        log(f"  {k:18s} {counts[k]:>4}  {100*counts[k]/total:5.1f}%")
    log(f"\n编译率: {compiled}/{total} = {100*compiled/total:.1f}%")
    log(f"Pass@1 : {passed}/{total} = {100*passed/total:.1f}%")
    log(f"明细 -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

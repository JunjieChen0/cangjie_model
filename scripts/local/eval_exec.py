#!/usr/bin/env python3
"""仓颉执行评测：编译生成代码 + 比对 stdout。跨平台，支持 stdx。

两种模式：
  ref  编译 reference_code，验证评测集本身是否可复现（跑不通的条目应剔除）
  gen  编译 generated_code，算 pass@1

判定顺序：编译 -> 运行 -> 比对 stdout。任一环节失败即判失败。
非确定性条目（PID/时间/随机/内存地址）在精确比对失败后会再试一次数字掩码比对。

stdx 处理：自动从 import 语句推断需要链接的库，编译时加 --import-path 和
--link-options -l，运行前把 stdx 动态库目录加入库搜索路径。
Windows 上 stdx 预编译包与 MinGW 工具链 ABI 不匹配（运行期 127），Linux 上正常。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
EXE = "main.exe" if IS_WIN else "main"
DEFAULT_CJC = r"D:\cangjie\bin\cjc.exe" if IS_WIN else "/opt/cangjie/cangjie/bin/cjc"
DIGITS = re.compile(r"\d+")
STDX_IMPORT = re.compile(r"import\s+(stdx(?:\.[A-Za-z0-9_]+)+)")


def decode(b: bytes) -> str:
    for enc in ("utf-8", "gbk", "utf-8-sig"):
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


def mask_numbers(s: str) -> str:
    return DIGITS.sub("<N>", s)


def stdx_libs(code: str) -> list[str]:
    """从 import 语句推断要链接的 stdx 库名。"""
    seen = []
    for m in STDX_IMPORT.finditer(code):
        pkg = m.group(1).rstrip(".")
        if pkg not in seen:
            seen.append(pkg)
    return seen


def build_env(stdx_dir: str | None) -> dict:
    env = dict(os.environ)
    if not stdx_dir:
        return env
    if IS_WIN:
        env["PATH"] = stdx_dir + os.pathsep + env.get("PATH", "")
    else:
        env["LD_LIBRARY_PATH"] = stdx_dir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    return env


def compile_and_run(code: str, workdir: Path, cjc: str, stdx_dir: str | None,
                    compile_timeout: int, run_timeout: int) -> dict:
    src = workdir / "main.cj"
    exe = workdir / EXE
    src.write_text(code, encoding="utf-8")

    cmd = [cjc, str(src), "-o", str(exe)]
    libs = stdx_libs(code) if stdx_dir else []
    if stdx_dir and libs:
        cmd += ["--import-path", stdx_dir]
        link = f"-L{stdx_dir} " + " ".join(f"-l{l}" for l in libs)
        cmd += ["--link-options", link]

    env = build_env(stdx_dir)

    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(workdir), capture_output=True,
                           timeout=compile_timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "compile_timeout", "detail": "", "sec": time.time() - t0}
    compile_sec = time.time() - t0

    if p.returncode != 0 or not exe.exists():
        return {
            "status": "compile_error",
            "detail": decode(p.stderr or p.stdout)[:1500],
            "sec": compile_sec,
        }

    t1 = time.time()
    try:
        r = subprocess.run([str(exe)], cwd=str(workdir), capture_output=True,
                           timeout=run_timeout, env=env)
    except subprocess.TimeoutExpired as e:
        return {
            "status": "run_timeout",
            "detail": decode(e.stdout or b"")[:800],
            "sec": compile_sec + (time.time() - t1),
        }

    return {
        "status": "ran",
        "stdout": decode(r.stdout),
        "stderr": decode(r.stderr)[:800],
        "returncode": r.returncode,
        "sec": compile_sec + (time.time() - t1),
    }


def judge(res: dict, expected: str, deterministic: bool) -> tuple[str, str]:
    if res["status"] != "ran":
        return res["status"], ""
    got = normalize(res["stdout"])
    want = normalize(expected)
    if got == want:
        return "pass", got
    if not deterministic and mask_numbers(got) == mask_numbers(want):
        return "pass_masked", got
    if res["returncode"] != 0:
        return "runtime_error", got
    return "wrong_output", got


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--mode", choices=["ref", "gen"], default="gen")
    ap.add_argument("--cjc", default=DEFAULT_CJC)
    ap.add_argument("--stdx-dir", default=None,
                    help="stdx dynamic 库目录；给了才会处理 stdx import")
    ap.add_argument("--out", default=None)
    ap.add_argument("--compile-timeout", type=int, default=90)
    ap.add_argument("--run-timeout", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-platform", action="store_true")
    args = ap.parse_args()

    if not Path(args.cjc).exists():
        print(f"找不到 cjc: {args.cjc}", file=sys.stderr)
        return 1

    rows = []
    with open(args.input, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    if args.limit > 0:
        rows = rows[: args.limit]

    code_key = "reference_code" if args.mode == "ref" else "generated_code"
    out_path = Path(args.out or f"exec_{args.mode}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    counts: dict[str, int] = {}
    t_all = time.time()
    with out_path.open("w", encoding="utf-8") as fout:
        for i, r in enumerate(rows, 1):
            if args.skip_platform and r.get("platform_restricted"):
                verdict, got, detail = "skipped_platform", "", ""
            else:
                code = r.get(code_key) or ""
                if not code.strip():
                    verdict, got, detail = "empty_code", "", ""
                else:
                    tmp = Path(tempfile.mkdtemp(prefix="cjeval_"))
                    try:
                        res = compile_and_run(
                            code, tmp, args.cjc, args.stdx_dir,
                            args.compile_timeout, args.run_timeout,
                        )
                        verdict, got = judge(
                            res, r.get("expected_stdout", ""),
                            r.get("deterministic", True),
                        )
                        detail = res.get("detail", "")
                    finally:
                        shutil.rmtree(tmp, ignore_errors=True)

            counts[verdict] = counts.get(verdict, 0) + 1
            fout.write(
                json.dumps(
                    {
                        "id": r["id"],
                        "sample": r.get("sample", 0),
                        "title": r.get("title", ""),
                        "verdict": verdict,
                        "actual_stdout": got,
                        "expected_stdout": r.get("expected_stdout", ""),
                        "detail": detail,
                        "deterministic": r.get("deterministic", True),
                        "platform_restricted": r.get("platform_restricted", False),
                        "uses_stdx": bool(stdx_libs(r.get(code_key) or "")),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            if i % 20 == 0 or i == len(rows):
                print(f"  {i}/{len(rows)}  {counts}", flush=True)

    n = len(rows)
    passed = counts.get("pass", 0) + counts.get("pass_masked", 0)
    print(f"\n=== {args.mode} 模式（{n} 条，{time.time()-t_all:.0f}s）===")
    for k in sorted(counts):
        print(f"  {k:<20}{counts[k]:>5}  {100*counts[k]/n:5.1f}%")
    print(f"\npass@1（含掩码比对）: {passed}/{n} = {100*passed/max(n,1):.1f}%")
    print(f"明细 -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

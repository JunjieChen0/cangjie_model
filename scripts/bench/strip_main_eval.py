#!/usr/bin/env python3
"""格式归一化复核：剥离模型输出中的顶层 main() 块后重新评测。

背景：HumanEval 的评测是「模型输出 + test」，test 自带 main()。
SFT 模型习得「输出必带 main()」的约定后，二者冲突导致编译必败（通过率恒为 0）。
这属于格式约定不匹配，而非能力差异。

本脚本用花括号配对定位并移除顶层 `main(...) { ... }` 块，再走原评测流程，
给出「格式归一化后」的干净数字，与重生成结果交叉验证。

安全性：只有当剔除 main 后仍保留了 `func`/`class` 声明时才采用；
若模型的解题逻辑本身写在 main 里（剔除后无函数定义），则保留原样（判失败）。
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

STDX_LIBS = [
    "stdx.encoding.json", "stdx.serialization.serialization", "stdx.net.http",
    "stdx.net.tls", "stdx.logger", "stdx.log", "stdx.encoding.url",
    "stdx.encoding.json.stream", "stdx.crypto.keys", "stdx.crypto.x509",
    "stdx.encoding.hex", "stdx.encoding.base64", "stdx.crypto.crypto",
    "stdx.crypto.digest", "stdx.compress.zlib", "stdx.compress",
]

MAIN_START = re.compile(r"^\s*(?:func\s+)?main\s*\(", re.MULTILINE)


def decode(b: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def strip_main(code: str) -> tuple[str, bool]:
    """移除顶层 main 块。返回 (新代码, 是否改动)。"""
    m = MAIN_START.search(code)
    if not m:
        return code, False
    # 从 main 起点向后找第一个 '{'，再做花括号配对
    i = code.find("{", m.end())
    if i == -1:
        return code, False
    depth = 0
    j = i
    while j < len(code):
        if code[j] == "{":
            depth += 1
        elif code[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    if depth != 0:
        return code, False
    stripped = code[: m.start()] + code[j + 1:]
    # 剔除后必须仍有函数/类定义，否则说明逻辑就在 main 里
    if not re.search(r"\bfunc\s|\bclass\s", stripped):
        return code, False
    return stripped, True


def compile_and_assess(program: str, workdir: Path, cjc: str, stdx_dir: str,
                       ct: int, rt: int) -> str:
    src = workdir / "main.cj"
    exe = workdir / EXE
    src.write_text(program, encoding="utf-8")
    RT = "/opt/cangjie/cangjie/runtime/lib/linux_x86_64_cjnative"
    link = (f"-L{stdx_dir}/dynamic/stdx -L{stdx_dir}/static/stdx -L{RT} -L{stdx_dir} "
            + " ".join(f"-l{l}" for l in STDX_LIBS) + " -ldl")
    cmd = [cjc, str(src), "-o", str(exe), "--import-path", stdx_dir,
           "--link-options", link]
    import os
    env = {"PATH": "/usr/bin:/bin", "HOME": str(workdir),
           "CANGJIE_HOME": "/opt/cangjie/cangjie",
           "LD_LIBRARY_PATH": f"{stdx_dir}/dynamic/stdx:{RT}:/opt/cangjie/cangjie/lib"}
    for k in ("LD_LIBRARY_PATH", "CANGJIE_HOME", "CANGJIE_PATH"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    try:
        p = subprocess.run(cmd, cwd=str(workdir), capture_output=True, timeout=ct, env=env)
    except subprocess.TimeoutExpired:
        return "compile_timeout"
    if p.returncode != 0 or not exe.exists():
        return "compile_error"
    try:
        r = subprocess.run([str(exe)], cwd=str(workdir), capture_output=True, timeout=rt, env=env)
    except subprocess.TimeoutExpired:
        return "run_timeout"
    return "pass" if r.returncode == 0 else "assert_failed"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--bench", default="HumanEval_Cangjie.jsonl")
    ap.add_argument("--out-prefix", default="cjbres_stripped")
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", required=True)
    args = ap.parse_args()

    bench = {}
    for line in open(args.bench, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            bench[str(r["id"])] = r

    for tag in args.tags:
        gpath = Path(f"cjb_{tag}_HE.jsonl")
        if not gpath.exists():
            print(f"跳过 {tag}（无生成文件）")
            continue
        gens = {}
        for line in gpath.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                gens[str(r["id"])] = r

        n_changed = 0
        res = {}
        t0 = time.time()
        for i, g in gens.items():
            if i not in bench:
                continue
            code = g.get("generated_code") or ""
            code2, changed = strip_main(code)
            if changed:
                n_changed += 1
            tmp = Path(tempfile.mkdtemp(prefix="strip_"))
            try:
                verdict = compile_and_assess(code2 + "\n" + bench[i]["test"],
                                             tmp, args.cjc, args.stdx_dir, 120, 20)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            res[i] = verdict

        out = Path(f"{args.out_prefix}_{tag}_HE.jsonl")
        with out.open("w", encoding="utf-8") as f:
            for i, v in res.items():
                f.write(json.dumps({"id": i, "verdict": v}, ensure_ascii=False) + "\n")
        n = len(res)
        k = sum(1 for v in res.values() if v == "pass")
        print(f"{tag}: {n} 题，剥离 main 的 {n_changed} 个，"
              f"Pass@1 {100*k/n:.1f}%，{time.time()-t0:.0f}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

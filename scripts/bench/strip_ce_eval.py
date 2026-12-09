#!/usr/bin/env python3
"""ClassEval-Cangjie 的同口径复评：剥离模型输出中额外的顶层 main() 后重跑断言。

与 HumanEval 的差异：ClassEval 的 test 是列表，每条都是自带 main() 的完整程序，
按官方协议逐条独立编译运行，全部通过才算该题通过。

只做编译与运行，不重新生成。输出字段与 eval_cangjiebench.py 完全一致，
便于 84/82 题汇总与配对检验。

用法（在评测目录运行，需 cjc 与 stdx）：
    python strip_ce_eval.py --tags ab_a_cpt ab_b_cpt --out-prefix cjbres_stripped \
        --bench ClassEval_Cangjie.jsonl \
        --cjc /opt/cangjie/cangjie/bin/cjc \
        --stdx-dir /home/ubuntu/cangjie-eval/linux_x86_64_llvm
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import eval_cangjiebench as ev
from strip_main_eval import strip_main

IS_WIN = sys.platform.startswith("win")
EXE = "main.exe" if IS_WIN else "main"
RT = "/opt/cangjie/cangjie/runtime/lib/linux_x86_64_cjnative"


def run_one(program: str, workdir: Path, cjc: str, stdx_dir: str,
            ct: int, rt: int) -> dict:
    src = workdir / "main.cj"
    exe = workdir / EXE
    src.write_text(program, encoding="utf-8")
    link = (f"-L{stdx_dir}/dynamic/stdx -L{stdx_dir}/static/stdx -L{RT} -L{stdx_dir} "
            + " ".join(f"-l{l}" for l in ev.STDX_LIBS) + " -ldl")
    cmd = [cjc, str(src), "-o", str(exe), "--import-path", stdx_dir,
           "--link-options", link]
    env = {"PATH": "/usr/bin:/bin", "HOME": str(workdir),
           "CANGJIE_HOME": "/opt/cangjie/cangjie",
           "LD_LIBRARY_PATH": f"{stdx_dir}/dynamic/stdx:{RT}:/opt/cangjie/cangjie/lib"}
    try:
        p = subprocess.run(cmd, cwd=str(workdir), capture_output=True,
                           timeout=ct, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "compile_timeout", "detail": ""}
    if p.returncode != 0 or not exe.exists():
        return {"status": "compile_error", "detail": ev.decode(p.stderr)[:300]}
    try:
        r = subprocess.run([str(exe)], cwd=str(workdir), capture_output=True,
                           timeout=rt, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "run_timeout", "detail": ""}
    if r.returncode == 0:
        return {"status": "ran", "returncode": 0, "stderr": "", "stdout": ""}
    return {"status": "ran", "returncode": r.returncode,
            "stderr": ev.decode(r.stderr), "stdout": ev.decode(r.stdout)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--bench", default="ClassEval_Cangjie.jsonl")
    ap.add_argument("--out-prefix", default="cjbres_stripped")
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", required=True)
    ap.add_argument("--compile-timeout", type=int, default=120)
    ap.add_argument("--run-timeout", type=int, default=20)
    args = ap.parse_args()

    bench = ev.load_bench(args.bench)
    for tag in args.tags:
        gpath = Path(f"cjb_{tag}_CE.jsonl")
        if not gpath.exists():
            print(f"跳过 {tag}（无生成文件）")
            continue
        gens = {}
        for line in gpath.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                gens[str(r["id"])] = r

        n_changed = 0
        counts = {}
        t0 = time.time()
        out = Path(f"{args.out_prefix}_{tag}_CE.jsonl")
        with out.open("w", encoding="utf-8") as fout:
            for i, g in gens.items():
                info = bench[i]
                code = g.get("generated_code") or ""
                code2, changed = strip_main(code)
                n_changed += int(changed)
                verdict, detail, sub = "empty_code", "", []
                if code2.strip():
                    verdict = "pass"
                    for ti, t in enumerate(info["test"]):
                        program = ev.build_program(code2, t, info["kind"])
                        tmp = Path(tempfile.mkdtemp(prefix="cjce_"))
                        try:
                            res = run_one(program, tmp, args.cjc, args.stdx_dir,
                                          args.compile_timeout, args.run_timeout)
                        finally:
                            shutil.rmtree(tmp, ignore_errors=True)
                        if res["status"] != "ran":
                            v, d = res["status"], res.get("detail", "")
                        elif res["returncode"] == 0:
                            v, d = "pass", ""
                        else:
                            v = "assert_failed"
                            d = (res.get("stderr") or res.get("stdout") or "")[:300]
                        sub.append({"test_idx": ti, "verdict": v})
                        if v != "pass" and verdict == "pass":
                            verdict, detail = v, d
                counts[verdict] = counts.get(verdict, 0) + 1
                fout.write(json.dumps({
                    "id": i, "kind": info["kind"], "verdict": verdict,
                    "detail": detail, "n_tests": len(sub),
                    "n_tests_passed": sum(1 for s in sub if s["verdict"] == "pass"),
                    "sub": sub,
                }, ensure_ascii=False) + "\n")

        n = len(gens)
        k = counts.get("pass", 0)
        print(f"{tag}: {n} 题，剥离 main 的 {n_changed} 个，Pass@1 {100 * k / n:.1f}%"
              f"，{time.time() - t0:.0f}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

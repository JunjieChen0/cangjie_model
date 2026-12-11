#!/usr/bin/env python3
"""格式对照 F0 验证：原程序 与「转换后程序 + 驱动 main」在同一环境编译运行，比较完整 stdout 与退出码。

在评测机上运行（与 eval_cangjiebench.py 同目录，环境变量同 eval_tags.sh）：
  python3 verify_fn_sft.py --pairs fn_pairs.jsonl --out fn_verify.jsonl --stdx-dir $STDX/static/stdx [--workers 4]
状态：equal 等价；differ 输出或退出码不同；nondet 原程序自身两次运行不一致（不可判定）；
      orig_fail 原程序未能编译运行；fn_fail 转换后未能编译运行（原程序可以）。已写出的 key 会跳过。
"""
import argparse
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from eval_cangjiebench import STDX_LIBS, decode


def build_run(program: str, cjc: str, stdx: str, ct: int, rt: int) -> dict:
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "main.cj").write_text(program, encoding="utf-8")
        link = f"-L{stdx} " + " ".join(f"-l{l}" for l in STDX_LIBS) + " -ldl"
        env = {"PATH": "/usr/bin:/bin", "HOME": d}
        for k in ("LD_LIBRARY_PATH", "CANGJIE_HOME", "CANGJIE_PATH"):
            if os.environ.get(k):
                env[k] = os.environ[k]
        try:
            p = subprocess.run([cjc, "main.cj", "-o", "prog", "--import-path", stdx, "--link-options", link],
                               cwd=d, capture_output=True, timeout=ct, env=env)
        except subprocess.TimeoutExpired:
            return {"ok": False, "why": "compile_timeout"}
        if p.returncode != 0:
            return {"ok": False, "why": "compile_error: " + decode(p.stderr or p.stdout)[:300]}
        runs = []
        for _ in range(2):
            try:
                r = subprocess.run(["./prog"], cwd=d, capture_output=True, timeout=rt, env=env,
                                   stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                return {"ok": False, "why": "run_timeout"}
            runs.append((r.returncode, decode(r.stdout)))
        return {"ok": True, "runs": runs}


def judge(x: dict, a) -> dict:
    o = build_run(x["orig"], a.cjc, a.stdx_dir, a.compile_timeout, a.run_timeout)
    if not o["ok"]:
        return {"key": x["key"], "status": "orig_fail", "detail": o["why"]}
    f = build_run(x["fn"], a.cjc, a.stdx_dir, a.compile_timeout, a.run_timeout)
    if not f["ok"]:
        return {"key": x["key"], "status": "fn_fail", "detail": f["why"]}
    if o["runs"][0] != o["runs"][1]:
        return {"key": x["key"], "status": "nondet", "detail": ""}
    same = f["runs"][0] == o["runs"][0]
    return {"key": x["key"], "status": "equal" if same else "differ",
            "detail": "" if same else f"rc {o['runs'][0][0]}->{f['runs'][0][0]}"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cjc", default="/opt/cangjie/cangjie/bin/cjc")
    ap.add_argument("--stdx-dir", required=True)
    ap.add_argument("--compile-timeout", type=int, default=120)
    ap.add_argument("--run-timeout", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    done = set()
    if Path(a.out).exists():
        done = {json.loads(l)["key"] for l in open(a.out, encoding="utf-8") if l.strip()}
    todo = [x for x in map(json.loads, open(a.pairs, encoding="utf-8")) if x["key"] not in done]
    print(f"待验证 {len(todo)}，已完成 {len(done)}", flush=True)
    with open(a.out, "a", encoding="utf-8") as fo, ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(judge, x, a) for x in todo]
        for i, fu in enumerate(as_completed(futs), 1):
            fo.write(json.dumps(fu.result(), ensure_ascii=False) + "\n")
            fo.flush()
            if i % 100 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

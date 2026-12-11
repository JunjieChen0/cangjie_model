"""编译一次，运行 N 次，统计退出码（用于 Kimi-K2 #32 非确定性留证）。"""
import os, subprocess, sys, tempfile, collections
from pathlib import Path
from eval_cangjiebench import STDX_LIBS
src, n, stdx = sys.argv[1], int(sys.argv[2]), os.environ["STDX"] + "/static/stdx"
cjc = os.environ["CANGJIE_HOME"] + "/bin/cjc"
with tempfile.TemporaryDirectory() as d:
    Path(d, "main.cj").write_text(Path(src).read_text(encoding="utf-8"), encoding="utf-8")
    link = f"-L{stdx} " + " ".join(f"-l{x}" for x in STDX_LIBS) + " -ldl"
    p = subprocess.run([cjc, "main.cj", "-o", "prog", "--import-path", stdx, "--link-options", link], cwd=d, capture_output=True)
    print("compile rc", p.returncode)
    c = collections.Counter()
    for k in range(n):
        try:
            r = subprocess.run(["./prog"], cwd=d, capture_output=True, timeout=60)
            c[r.returncode] += 1
        except subprocess.TimeoutExpired:
            c["timeout"] += 1
    print("runs", n, "exit codes", dict(c), "pass(rc=0)", c[0])

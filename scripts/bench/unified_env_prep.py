# 为 26 个 HumanEval 标签各生成一份只含「含 main(」条目的生成文件，generated_code 换成 strip_main 后的代码。
import json, re, glob, os, sys
repo, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "scripts/bench"))
from strip_main_eval import strip_main
M = re.compile(r'\bmain\s*\(')
tot = changed = 0
for sp in sorted(glob.glob(f"{repo}/results/stripped/cjbres_stripped_*_HE.jsonl")):
    tag = os.path.basename(sp)[16:-9]
    rows = []
    for j in map(json.loads, open(f"{repo}/results/cangjiebench/cjb_{tag}_HE.jsonl", encoding="utf8")):
        code = j["generated_code"] or ""
        if M.search(code):
            c2, ch = strip_main(code)
            changed += ch
            rows.append({"id": j["id"], "generated_code": c2, "stripped": ch})
    tot += len(rows)
    if rows:
        with open(f"{out}/cjb_{tag}_HE.jsonl", "w", encoding="utf8", newline="\n") as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("items", tot, "changed", changed, "files", len(os.listdir(out)))

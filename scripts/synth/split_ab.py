#!/usr/bin/env python3
"""把 build_ab_groups.py --mode policy 的产物拆成训练用的 sft_train / sft_eval。

规则（与实际入训的 data/ab_a、data/ab_b 逐字节一致，见 results/analysis/ab_rebuild.md）：
只保留 instruction / output 两个字段，random.Random(42) 打乱，前 82 条为 eval，其余为 train。

用法：
    python scripts/synth/split_ab.py data/ab_main/sft_Apolicy.jsonl data/ab_a
    python scripts/synth/split_ab.py data/ab_main/sft_Bpolicy.jsonl data/ab_b
"""

import json
import random
import sys
from pathlib import Path

SEED = 42
N_EVAL = 82


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 1
    src, out = Path(sys.argv[1]), Path(sys.argv[2]) / "sft"
    rows = [json.loads(l) for l in src.open(encoding="utf-8") if l.strip()]
    pairs = [{"instruction": r["instruction"], "output": r["output"]} for r in rows]
    random.Random(SEED).shuffle(pairs)
    out.mkdir(parents=True, exist_ok=True)
    for name, part in (("eval", pairs[:N_EVAL]), ("train", pairs[N_EVAL:])):
        with (out / f"sft_{name}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{out / f'sft_{name}.jsonl'}  {len(part)} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())

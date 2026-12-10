#!/usr/bin/env python3
"""在 CangjieBench 上生成：HumanEval-Cangjie（164）+ ClassEval-Cangjie（84）。

与 generate.py 的区别：CangjieBench 的题是「补全函数/类」，prompt 是带空函数体
的代码骨架，需要用代码补全的指令模板，而不是文档集那种「写一个程序」的模板。

输出 JSONL，含 id / generated_code / raw_output，可直接喂给 eval_cangjiebench.py。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

FENCE = re.compile(r"```(?:cangjie|cj)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)

PROMPT_TMPL = """下面是一段仓颉（Cangjie）代码骨架，函数体是空的。请补全它，使其通过测试。

```cangjie
{prompt}
```

要求：
- 输出**完整**的代码，包含所有 import 和完整的函数/类实现
- 保持函数签名和类结构不变
{extra}- 只输出代码，不要解释
"""

# 两种 prompt 口径。orig 是已报告主结果所用的版本（seed42 及其余条件）；
# nomain 额外声明测试会自带 main —— seed7 的存档输出即用此版本生成（见 SEEDS_PLAN.md）。
PROMPT_EXTRA = {
    "orig": "",
    "nomain": "- **不要输出 main 函数** —— 测试代码会自己提供 main，重复定义会导致编译失败\n",
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_jsonl(path: str) -> list[dict]:
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def extract_code(text: str) -> str:
    """取出模型代码。不做「只给函数体就拼回骨架」的补救 —— 那样会拼出
    函数体在 `}` 之后的畸形代码。不完整就让编译器拒绝，判定更诚实。"""
    m = FENCE.search(text)
    return (m.group(1).strip() if m else text.strip())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", required=True)
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--bench", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-new-tokens", type=int, default=1024)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--prompt", choices=sorted(PROMPT_EXTRA), default="orig",
                    help="prompt 口径：orig（主结果）或 nomain（声明不要输出 main）")
    args = ap.parse_args()

    rows = load_jsonl(args.bench)
    if args.limit:
        rows = rows[: args.limit]
    kind = "classeval" if isinstance(rows[0]["test"], list) else "humaneval"
    log(f"{kind}: {len(rows)} 题  {'LoRA: ' + args.adapter if args.adapter else '基座'}")

    tokenizer = AutoTokenizer.from_pretrained(args.model_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"

    kw = dict(device_map={"": 0}, trust_remote_code=True)
    try:
        model = AutoModelForCausalLM.from_pretrained(args.model_path,
                                                     dtype=torch.bfloat16, **kw)
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(args.model_path,
                                                     torch_dtype=torch.bfloat16, **kw)
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
        log("已加载 LoRA")
    model.eval()
    model.config.use_cache = True

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with out.open("w", encoding="utf-8") as f:
        for n, r in enumerate(rows, 1):
            text = tokenizer.apply_chat_template(
                [{"role": "user", "content": PROMPT_TMPL.format(prompt=r["prompt"],
                                                                   extra=PROMPT_EXTRA[args.prompt])}],
                tokenize=False, add_generation_prompt=True,
            )
            inputs = tokenizer(text, return_tensors="pt").to(model.device)
            with torch.no_grad():
                o = model.generate(**inputs, max_new_tokens=args.max_new_tokens,
                                   do_sample=False,
                                   pad_token_id=tokenizer.pad_token_id)
            gen = tokenizer.decode(o[0][inputs["input_ids"].shape[1]:],
                                   skip_special_tokens=True)
            f.write(json.dumps({
                "id": r["id"],
                "kind": kind,
                "prompt": r["prompt"],
                "raw_output": gen,
                "generated_code": extract_code(gen),
                "model": args.adapter or "base",
                "prompt_variant": args.prompt,
            }, ensure_ascii=False) + "\n")
            f.flush()
            if n % 20 == 0 or n == len(rows):
                el = time.time() - t0
                log(f"  {n}/{len(rows)}  {n/max(el,1e-9):.2f} 题/秒  "
                    f"peak {torch.cuda.max_memory_allocated()/1e9:.1f}GB")

    log(f"完成 {len(rows)} 题，{(time.time()-t0)/60:.1f} 分钟 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

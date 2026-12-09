#!/usr/bin/env python3
"""用留出评测集做生成自检 / 采样。

不做编译判定：魔搭实例上没有仓颉 SDK，生成结果落盘成 JSONL，
拿到本地再用 cjc 编译 + 比对 stdout 算 pass@1。

不带 --adapter 时跑的是基座模型，用作论文里的 zero-shot 基线。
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


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def extract_code(text: str) -> str:
    """从生成结果里取出仓颉代码；没有围栏就按原样返回。"""
    m = FENCE.search(text)
    return m.group(1).strip() if m else text.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", default="/mnt/workspace/cangjie/models/qwen25-coder-7b")
    ap.add_argument("--adapter", default=None, help="LoRA 适配器目录；省略则跑基座")
    ap.add_argument("--bench", default="/mnt/workspace/cangjie/data/benchmark/cangjie_eval.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-new-tokens", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0, help="0 表示全部")
    ap.add_argument("--num-samples", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    torch.manual_seed(args.seed)

    rows = load_jsonl(args.bench)
    if args.limit > 0:
        rows = rows[: args.limit]
    log(f"评测项: {len(rows)}  采样数: {args.num_samples}  "
        f"{'基座(zero-shot)' if not args.adapter else 'LoRA: ' + args.adapter}")

    tokenizer = AutoTokenizer.from_pretrained(args.model_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"

    kw = dict(device_map={"": 0}, trust_remote_code=True)
    try:
        model = AutoModelForCausalLM.from_pretrained(args.model_path, dtype=torch.bfloat16, **kw)
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(args.model_path, torch_dtype=torch.bfloat16, **kw)

    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
        log("已加载 LoRA 适配器")
    model.eval()
    model.config.use_cache = True

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    n_done = 0
    with out_path.open("w", encoding="utf-8") as f:
        for item in rows:
            msgs = [{"role": "user", "content": item["prompt"]}]
            text = tokenizer.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True
            )
            inputs = tokenizer(text, return_tensors="pt").to(model.device)
            with torch.no_grad():
                outs = model.generate(
                    **inputs,
                    max_new_tokens=args.max_new_tokens,
                    do_sample=args.temperature > 0,
                    temperature=args.temperature if args.temperature > 0 else None,
                    top_p=0.95 if args.temperature > 0 else None,
                    num_return_sequences=args.num_samples,
                    pad_token_id=tokenizer.pad_token_id,
                )
            prompt_len = inputs["input_ids"].shape[1]
            for k in range(outs.shape[0]):
                gen = tokenizer.decode(outs[k][prompt_len:], skip_special_tokens=True)
                f.write(
                    json.dumps(
                        {
                            "id": item["id"],
                            "sample": k,
                            "title": item["title"],
                            "prompt": item["prompt"],
                            "raw_output": gen,
                            "generated_code": extract_code(gen),
                            "reference_code": item["reference_code"],
                            "expected_stdout": item["expected_stdout"],
                            "deterministic": item.get("deterministic", True),
                            "nondet_reasons": item.get("nondet_reasons", []),
                            "platform_restricted": item.get("platform_restricted", False),
                            "model": args.adapter or "base",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                n_done += 1

            if (rows.index(item) + 1) % 10 == 0:
                el = time.time() - t0
                log(f"{rows.index(item)+1}/{len(rows)}  "
                    f"{n_done/max(el,1e-9):.2f} 条/秒  "
                    f"peak {torch.cuda.max_memory_allocated()/1e9:.2f}GB")

    el = time.time() - t0
    log(f"完成 {n_done} 条生成，{el/60:.1f} 分钟 -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""仓颉特化模型训练脚本（魔搭 A10 24GB）。

不用 transformers.Trainer / TrainingArguments：镜像里的 transformers 是 5.x 大版本，
API 变动频繁，之前在 Kaggle 上已因 warmup_ratio 被移除而中断。手写循环可以完全避开
这类漂移，代价只是多几十行。

显存预算（A10 实际约 22.5 GB）：
  bf16 基座 15.3 GB + fp32 LoRA/梯度/Adam 状态约 0.6 GB + 激活与 logits 约 2-3 GB
  ≈ 18-19 GB，所以 7B 可以走 bf16 LoRA 免量化，不需要 bitsandbytes。
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class CangjieDataset(Dataset):
    def __init__(self, rows, tokenizer, mode: str, max_len: int):
        self.examples = []
        n_trunc = 0
        n_chunks = 0
        for r in rows:
            if mode == "sft":
                msgs = [{"role": "user", "content": r["instruction"]}]
                prefix = tokenizer.apply_chat_template(
                    msgs, tokenize=False, add_generation_prompt=True
                )
                full = prefix + r["output"] + tokenizer.eos_token
                p_ids = tokenizer(prefix, add_special_tokens=False)["input_ids"]
                f_ids = tokenizer(full, add_special_tokens=False)["input_ids"]
                labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
                if len(f_ids) > max_len:
                    n_trunc += 1
                f_ids = f_ids[:max_len]
                labels = labels[:max_len]
                if not any(x != -100 for x in labels):
                    continue  # 全被掩码的样本对 loss 无贡献
                self.examples.append((f_ids, labels))
            else:
                # CPT 语料是整篇文档（平均约 4900 token），直接截断会丢掉大部分内容。
                # 改为切成 max_len 的块，保留全部文本。
                ids = tokenizer(r["text"], add_special_tokens=False)["input_ids"]
                for start in range(0, len(ids), max_len):
                    chunk = ids[start:start + max_len]
                    if len(chunk) < 128:
                        continue  # 丢掉过短的尾块，避免噪声
                    self.examples.append((chunk, list(chunk)))
                    n_chunks += 1

        self.n_trunc = n_trunc
        self.n_chunks = n_chunks

    def __len__(self) -> int:
        return len(self.examples)

    def __getitem__(self, i):
        ids, labels = self.examples[i]
        return {"input_ids": ids, "labels": labels}


def make_collator(pad_id: int):
    def collate(feats):
        maxlen = max(len(f["input_ids"]) for f in feats)
        ids, labels, mask = [], [], []
        for f in feats:
            n = len(f["input_ids"])
            pad = maxlen - n
            ids.append(f["input_ids"] + [pad_id] * pad)
            labels.append(f["labels"] + [-100] * pad)
            mask.append([1] * n + [0] * pad)
        return {
            "input_ids": torch.tensor(ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
            "attention_mask": torch.tensor(mask, dtype=torch.long),
        }

    return collate


def lr_at(step: int, total: int, warmup: int, peak: float) -> float:
    if step < warmup:
        return peak * (step + 1) / max(1, warmup)
    prog = (step - warmup) / max(1, total - warmup)
    return peak * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))


def build_model(args):
    log(f"加载基座 {args.model_path} (bf16, 免量化)")
    load_kwargs = dict(
        device_map={"": 0},
        trust_remote_code=True,
    )
    # transformers 5.x 把 torch_dtype 改名为 dtype，旧名仍可用但会告警
    try:
        model = AutoModelForCausalLM.from_pretrained(
            args.model_path, dtype=torch.bfloat16, **load_kwargs
        )
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(
            args.model_path, torch_dtype=torch.bfloat16, **load_kwargs
        )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()

    lora = LoraConfig(
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
    )
    model = get_peft_model(model, lora)

    # LoRA 参数提到 fp32：AdamW 的二阶矩在 bf16 下精度不够
    n_fp32 = 0
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.to(torch.float32)
            n_fp32 += p.numel()
    log(f"可训练参数(fp32): {n_fp32:,}")
    return model


def save_ckpt(model, tokenizer, out: Path, step: int, opt, meta: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out / "adapter")
    tokenizer.save_pretrained(out / "adapter")
    torch.save(
        {"step": step, "optimizer": opt.state_dict(), "meta": meta},
        out / "trainer_state.pt",
    )
    log(f"checkpoint 已存: {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", default="/mnt/workspace/cangjie/models/qwen25-coder-7b")
    ap.add_argument("--data-dir", default="/mnt/workspace/cangjie/data")
    ap.add_argument("--mode", choices=["sft", "cpt"], default="sft")
    ap.add_argument("--out-dir", default="/mnt/workspace/cangjie/runs/sft")
    ap.add_argument("--max-len", type=int, default=1024)
    ap.add_argument("--batch-size", type=int, default=2)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--epochs", type=float, default=3.0)
    ap.add_argument("--max-steps", type=int, default=-1, help="-1 表示按 epoch 跑完")
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--lora-alpha", type=int, default=32)
    ap.add_argument("--save-every", type=int, default=100)
    ap.add_argument("--log-every", type=int, default=10)
    ap.add_argument("--resume", default=None, help="checkpoint 目录，断点续训（保留优化器与步数）")
    ap.add_argument("--init-adapter", default=None,
                    help="只从该 checkpoint 加载 LoRA 权重，重置优化器与步数。"
                         "用于 CPT 之后接着做 SFT —— 用 --resume 会把 CPT 的步数带过来，"
                         "导致 SFT 循环一开始就判定已完成。")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    random.seed(args.seed)
    torch.manual_seed(args.seed)

    if not torch.cuda.is_bf16_supported():
        log("警告：当前 GPU 不支持 bf16，训练可能不稳定")

    data_dir = Path(args.data_dir)
    if args.mode == "sft":
        train_rows = load_jsonl(str(data_dir / "sft" / "sft_train.jsonl"))
    else:
        train_rows = load_jsonl(str(data_dir / "cpt" / "cpt_corpus.jsonl"))
    log(f"原始样本数: {len(train_rows)}")

    tokenizer = AutoTokenizer.from_pretrained(args.model_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    ds = CangjieDataset(train_rows, tokenizer, args.mode, args.max_len)
    log(f"有效样本: {len(ds)}  被截断: {ds.n_trunc}")
    if len(ds) == 0:
        log("没有有效样本，退出")
        return 1

    loader = DataLoader(
        ds,
        batch_size=args.batch_size,
        shuffle=True,
        collate_fn=make_collator(tokenizer.pad_token_id),
        drop_last=False,
    )

    model = build_model(args)

    steps_per_epoch = max(1, math.ceil(len(loader) / args.grad_accum))
    total_steps = (
        args.max_steps if args.max_steps > 0
        else max(1, int(steps_per_epoch * args.epochs))
    )
    warmup = max(1, int(total_steps * 0.05))
    log(f"每 epoch {steps_per_epoch} 步，总步数 {total_steps}，warmup {warmup}")

    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0, betas=(0.9, 0.999))

    start_step = 0
    if args.init_adapter:
        ck = Path(args.init_adapter) / "adapter"
        from peft import set_peft_model_state_dict
        st_file = ck / "adapter_model.safetensors"
        if st_file.exists():
            from safetensors.torch import load_file
            sd = load_file(str(st_file))
        else:
            sd = torch.load(ck / "adapter_model.bin", map_location="cpu")
        set_peft_model_state_dict(model, sd)
        for p in model.parameters():
            if p.requires_grad:
                p.data = p.data.to(torch.float32)
        n_tr = sum(p.numel() for p in model.parameters() if p.requires_grad)
        log(f"从适配器初始化权重: {args.init_adapter}  可训练参数 {n_tr:,}（优化器与步数重置）")

    if args.resume:
        ck = Path(args.resume)
        st = torch.load(ck / "trainer_state.pt", map_location="cpu", weights_only=False)
        opt.load_state_dict(st["optimizer"])
        start_step = st["step"]
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, ck / "adapter", is_trainable=True)
        log(f"从 step {start_step} 续训")

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    log(f"显存基线: {torch.cuda.memory_allocated()/1e9:.2f} GB")
    t_start = time.time()
    step = start_step
    micro = 0
    tokens_seen = 0
    running = 0.0
    n_running = 0

    model.train()
    done = False
    while not done:
        for batch in loader:
            batch = {k: v.to("cuda", non_blocking=True) for k, v in batch.items()}
            tokens_seen += int(batch["attention_mask"].sum())
            out = model(**batch)
            loss = out.loss / args.grad_accum
            loss.backward()
            running += float(out.loss.detach())
            n_running += 1
            micro += 1

            if micro % args.grad_accum == 0:
                cur_lr = lr_at(step, total_steps, warmup, args.lr)
                for g in opt.param_groups:
                    g["lr"] = cur_lr
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                opt.step()
                opt.zero_grad(set_to_none=True)
                step += 1

                if step % args.log_every == 0:
                    avg = running / max(1, n_running)
                    el = time.time() - t_start
                    log(
                        f"step {step}/{total_steps} loss {avg:.4f} lr {cur_lr:.2e} "
                        f"tok/s {tokens_seen/max(el,1e-9):,.0f} "
                        f"peak {torch.cuda.max_memory_allocated()/1e9:.2f}GB"
                    )
                    running, n_running = 0.0, 0

                if step % args.save_every == 0:
                    save_ckpt(model, tokenizer, out_root / f"ckpt-{step}", step, opt,
                              {"args": vars(args)})

                if step >= total_steps:
                    done = True
                    break

    save_ckpt(model, tokenizer, out_root / "final", step, opt, {"args": vars(args)})
    el = time.time() - t_start
    log(f"训练完成：{step} 步，{el/60:.1f} 分钟，"
        f"平均 {tokens_seen/max(el,1e-9):,.0f} tok/s，"
        f"峰值显存 {torch.cuda.max_memory_allocated()/1e9:.2f} GB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env bash
# 第二随机种子（seed=7）for CPT 条件的 A/B 对照。
# 目的：把「B 方向一致为正但未达显著」升级为可区分种子方差的证据。
set -u
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl

echo "=== SEED7 START $(date +%H:%M:%S) ==="

train_and_gen () {
  local g="$1" d="$2"
  echo "=== [S7] 训练 $g $(date +%H:%M:%S) ==="
  python scripts/train.py --model-path "$M" --data-dir "$d" --mode sft \
    --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
    --save-every 300 --log-every 50 --init-adapter runs/cpt/final \
    --seed 7 --out-dir "runs/s7_${g}_cpt" > "logs/s7_${g}_cpt.log" 2>&1
  local rc=$?
  echo "  训练退出码 $rc"
  if [ $rc -ne 0 ]; then return; fi
  python scripts/gen_cangjiebench.py --model-path "$M" \
    --adapter "runs/s7_${g}_cpt/final/adapter" --bench "$HE" \
    --out "runs/cjb_s7_${g}_cpt_HE.jsonl" > "logs/cjb_s7_${g}_cpt_HE.log" 2>&1
  echo "=== [S7] $g 完成 $(date +%H:%M:%S) ==="
}

train_and_gen a data/ab_a
train_and_gen b data/ab_b
echo "=== SEED7_DONE $(date +%H:%M:%S) ==="

#!/usr/bin/env bash
set -x
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
B=data/benchmark/cangjie_eval_verified.jsonl

# 1. 等当前 base+SFT 训练结束
while pgrep -f "train.py.*sft_old" > /dev/null 2>&1; do sleep 20; done
echo "=== [1] base+SFT 训练结束 ==="

# 2. 生成
python scripts/generate.py --model-path $M --adapter runs/sft_old/final/adapter \
  --bench $B --out runs/eval_sftold.jsonl > logs/gen_sftold.log 2>&1
echo "=== [2] base+SFT 生成完成 ==="

# 3. CPT + SFT(旧数据)：用 --init-adapter 只加载权重，重置优化器与步数
python scripts/train.py --model-path $M \
  --data-dir /root/autodl-tmp/cangjie/data/sft_old \
  --mode sft --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
  --save-every 200 --log-every 25 \
  --init-adapter runs/cpt/final \
  --out-dir /root/autodl-tmp/cangjie/runs/sftold_cpt \
  > logs/sftold_cpt.log 2>&1
echo "=== [3] CPT+SFT 训练结束 ==="

# 4. 生成
python scripts/generate.py --model-path $M --adapter runs/sftold_cpt/final/adapter \
  --bench $B --out runs/eval_sftold_cpt.jsonl > logs/gen_sftold_cpt.log 2>&1
echo "=== CHAIN_DONE ==="

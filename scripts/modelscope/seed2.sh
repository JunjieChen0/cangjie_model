#!/usr/bin/env bash
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl

while pgrep -f "supervisor.sh" > /dev/null 2>&1; do sleep 30; done
echo "=== 监督链结束，开始第二种子 $(date +%H:%M:%S) ==="

for spec in "a data/ab_a" "b data/ab_b"; do
  set -- $spec; g=$1; d=$2
  echo "=== [S2] 训练 $g $(date +%H:%M:%S) ==="
  python scripts/train.py --model-path $M --data-dir "$d" --mode sft \
    --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
    --save-every 300 --log-every 50 --init-adapter runs/cpt/final \
    --seed 7 --out-dir "runs/s2_${g}_cpt" > "logs/s2_${g}_cpt.log" 2>&1 \
    || echo "  TRAIN_FAIL s2_$g"
  python scripts/gen_cangjiebench.py --model-path $M \
    --adapter "runs/s2_${g}_cpt/final/adapter" --bench $HE \
    --out "runs/cjb_s2_${g}_cpt_HE.jsonl" > "logs/cjb_s2_${g}_cpt_HE.log" 2>&1 \
    || echo "  GEN_FAIL s2_$g"
  echo "=== [S2] $g 完成 $(date +%H:%M:%S) ==="
done
echo "=== SEED2_DONE $(date +%H:%M:%S) ==="

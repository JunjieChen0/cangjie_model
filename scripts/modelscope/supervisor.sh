#!/usr/bin/env bash
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
DOC=data/benchmark/cangjie_eval_verified.jsonl
HE=data/bench/HumanEval_Cangjie.jsonl
CE=data/bench/ClassEval_Cangjie.jsonl

echo "=== 等待 CangjieBench 生成链结束 $(date +%H:%M:%S) ==="
while pgrep -f "chain_cjb.sh" > /dev/null 2>&1; do sleep 30; done
echo "=== [A] 生成链结束 $(date +%H:%M:%S) ==="

train () {  # $1=name  $2=data-dir  $3=init-adapter(可空)
  echo "=== [T] 训练 $1 $(date +%H:%M:%S) ==="
  if [ -n "$3" ]; then
    python scripts/train.py --model-path $M --data-dir "$2" --mode sft \
      --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
      --save-every 300 --log-every 25 --init-adapter "$3" \
      --out-dir "runs/$1" > "logs/$1.log" 2>&1 || echo "  TRAIN_FAIL $1"
  else
    python scripts/train.py --model-path $M --data-dir "$2" --mode sft \
      --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
      --save-every 300 --log-every 25 \
      --out-dir "runs/$1" > "logs/$1.log" 2>&1 || echo "  TRAIN_FAIL $1"
  fi
  echo "=== [T] $1 完成 $(date +%H:%M:%S) ==="
}

gen () {  # $1=name
  echo "=== [G] 生成 $1 $(date +%H:%M:%S) ==="
  A="runs/$1/final/adapter"
  python scripts/generate.py --model-path $M --adapter $A --bench $DOC \
    --out "runs/eval_$1.jsonl" > "logs/gen_$1.log" 2>&1 || echo "  GEN_FAIL $1 doc"
  python scripts/gen_cangjiebench.py --model-path $M --adapter $A --bench $HE \
    --out "runs/cjb_${1}_HE.jsonl" > "logs/cjb_${1}_HE.log" 2>&1 || echo "  GEN_FAIL $1 HE"
  python scripts/gen_cangjiebench.py --model-path $M --adapter $A --bench $CE \
    --out "runs/cjb_${1}_CE.jsonl" > "logs/cjb_${1}_CE.log" 2>&1 || echo "  GEN_FAIL $1 CE"
  echo "=== [G] $1 完成 $(date +%H:%M:%S) ==="
}

train ab_a_base data/ab_a ""
gen   ab_a_base
train ab_b_base data/ab_b ""
gen   ab_b_base
train ab_a_cpt data/ab_a runs/cpt/final
gen   ab_a_cpt
train ab_b_cpt data/ab_b runs/cpt/final
gen   ab_b_cpt

echo "=== SUPERVISOR_DONE $(date +%H:%M:%S) ==="

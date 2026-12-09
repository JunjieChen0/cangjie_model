#!/usr/bin/env bash
set -x
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl
CE=data/bench/ClassEval_Cangjie.jsonl

run () {  # $1=tag  $2=adapter(可空)
  for b in HE CE; do
    bench=$([ "$b" = HE ] && echo $HE || echo $CE)
    if [ -n "$2" ]; then
      python scripts/gen_cangjiebench.py --model-path $M --adapter "$2" \
        --bench $bench --out runs/cjb_$1_$b.jsonl > logs/cjb_$1_$b.log 2>&1
    else
      python scripts/gen_cangjiebench.py --model-path $M \
        --bench $bench --out runs/cjb_$1_$b.jsonl > logs/cjb_$1_$b.log 2>&1
    fi
  done
  echo "=== DONE $1 ==="
}

run base ""
run cpt runs/cpt/final/adapter
run sftold runs/sft_old/final/adapter
run sftold_cpt runs/sftold_cpt/final/adapter
echo "=== CHAIN_CJB_DONE ==="

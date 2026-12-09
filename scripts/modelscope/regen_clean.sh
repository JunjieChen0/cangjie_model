#!/usr/bin/env bash
cd /root/autodl-tmp/cangjie
source venv/bin/activate
M=/root/autodl-tmp/cangjie/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl

# 等当前 CE 生成与监督链结束
while pgrep -f "gen_cangjiebench.py" > /dev/null 2>&1; do sleep 30; done
while pgrep -f "supervisor.sh" > /dev/null 2>&1; do sleep 30; done
echo "=== 开始干净重生成 $(date +%H:%M:%S) ==="

gen () {
  echo "=== [R] $1 $(date +%H:%M:%S) ==="
  if [ -n "$2" ]; then
    python scripts/gen_cangjiebench.py --model-path $M --adapter "$2" \
      --bench $HE --out "runs/cjb2_$1_HE.jsonl" > "logs/cjb2_$1_HE.log" 2>&1
  else
    python scripts/gen_cangjiebench.py --model-path $M \
      --bench $HE --out "runs/cjb2_$1_HE.jsonl" > "logs/cjb2_$1_HE.log" 2>&1
  fi
  echo "=== [R] $1 完成 $(date +%H:%M:%S) ==="
}

gen base ""
gen cpt runs/cpt/final/adapter
gen ab_a_base runs/ab_a_base/final/adapter
gen ab_b_base runs/ab_b_base/final/adapter
gen ab_a_cpt runs/ab_a_cpt/final/adapter
gen ab_b_cpt runs/ab_b_cpt/final/adapter
echo "=== REGEN_DONE $(date +%H:%M:%S) ==="

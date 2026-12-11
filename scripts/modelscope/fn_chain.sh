#!/usr/bin/env bash
# 训练格式对照（FORMAT_PLAN.md §3）：Function-only SFT，5 种子 × A/B，固定顺序。
# 超参、生成设置与 seeds_more.sh 完全相同，只换 --data-dir data/ab_{a,b}_fn 与标签 fn<seed>_<g>_cpt。
#   阶段 0  环境冒烟：存档 adapter 重生成 HE 前 20 题，须与存档逐字一致
#   阶段 1  按 42A 42B 7A 7B 1A 1B 2A 2B 3A 3B：训练 → orig 生成
#   阶段 2  同一顺序：nomain 生成
# 已完成的步骤跳过，可断点重跑。用法：nohup bash scripts/fn_chain.sh > logs/fn_chain.log 2>&1 &
set -u

ROOT=${ROOT:-/root/autodl-tmp/cangjie}
SEEDS=${SEEDS:-"42 7 1 2 3"}
STAGES=${STAGES:-"0 1 2"}
M=$ROOT/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl

cd "$ROOT" || exit 1
# shellcheck disable=SC1091
source venv/bin/activate
mkdir -p runs logs

for f in "$M/config.json" runs/cpt/final/adapter/adapter_config.json runs/ab_b_cpt/final/adapter/adapter_config.json \
         data/ab_a_fn/sft/sft_train.jsonl data/ab_b_fn/sft/sft_train.jsonl "$HE" \
         scripts/train.py scripts/gen_cangjiebench.py; do
  [ -e "$f" ] || { echo "缺少 $f"; exit 1; }
done

has () { [ -s "$1" ] && [ "$(wc -l < "$1")" -ge "${2:-164}" ]; }

gen () {  # $1=cond  $2=orig|nomain  $3=adapter  [$4=limit]  [$5=输出路径]
  local cond="$1" p="$2" ad="$3" lim="${4:-0}" short need
  short=$([ "$p" = nomain ] && echo nm || echo orig)
  need=$([ "$lim" = 0 ] && echo 164 || echo "$lim")
  local out="${5:-runs/cjb_${cond}_${short}_HE.jsonl}"
  if [ "$lim" = 0 ] && has "$out"; then echo "  [$cond/$short] 已有，跳过"; return 0; fi
  echo "=== [G] $cond × $p $(date +%H:%M:%S) ==="
  python scripts/gen_cangjiebench.py --model-path "$M" --adapter "$ad" --bench "$HE" \
    --prompt "$p" --limit "$lim" --out "$out" > "logs/$(basename "$out" .jsonl).log" 2>&1 && has "$out" "$need"
}

compare () {  # $1=存档  $2=新生成
  python - "$1" "$2" <<'PY'
import json, sys
ref = {str(json.loads(l)["id"]): json.loads(l)["raw_output"] for l in open(sys.argv[1], encoding="utf-8") if l.strip()}
new = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8") if l.strip()]
diff = [str(r["id"]) for r in new if r["raw_output"] != ref.get(str(r["id"]))]
print(f"  冒烟 {sys.argv[2]}: {len(new) - len(diff)}/{len(new)} 条与存档逐字一致")
sys.exit(1 if diff or not new else 0)
PY
}

train () {  # $1=seed $2=a|b
  local tag="fn$1_$2_cpt"
  [ -e "runs/$tag/final/adapter/adapter_config.json" ] && { echo "  [$tag] 已训练，跳过"; return 0; }
  echo "=== [T] $tag $(date +%H:%M:%S) ==="
  python scripts/train.py --model-path "$M" --data-dir "data/ab_$2_fn" --mode sft \
    --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
    --save-every 300 --log-every 50 --init-adapter runs/cpt/final \
    --seed "$1" --out-dir "runs/$tag" > "logs/$tag.log" 2>&1
}

echo "=== FN_CHAIN START $(date '+%F %T')  stages: $STAGES  seeds: $SEEDS ==="
python -c "import torch,transformers,peft;print('torch',torch.__version__,'transformers',transformers.__version__,'peft',peft.__version__,torch.cuda.get_device_name(0))"
fail=0

if [[ " $STAGES " == *" 0 "* ]]; then
  echo "=== 阶段 0：环境冒烟 ==="
  gen ab_b_cpt orig runs/ab_b_cpt/final/adapter 20 runs/smoke_fn_ab_b_cpt_orig.jsonl || exit 1
  compare runs/cjb_ab_b_cpt_HE.jsonl runs/smoke_fn_ab_b_cpt_orig.jsonl || { echo "SMOKE_FAIL"; exit 1; }
  echo "=== SMOKE_OK $(date +%H:%M:%S) ==="
fi

if [[ " $STAGES " == *" 1 "* ]]; then
  echo "=== 阶段 1：训练 + orig 生成 ==="
  for s in $SEEDS; do
    for g in a b; do
      if train "$s" "$g"; then
        gen "fn${s}_${g}_cpt" orig "runs/fn${s}_${g}_cpt/final/adapter" || { echo "  GEN_FAIL fn${s}_${g}_cpt orig"; fail=1; }
      else
        echo "  TRAIN_FAIL fn${s}_${g}_cpt"; fail=1
      fi
    done
  done
  echo "=== STAGE1_DONE $(date +%H:%M:%S) fail=$fail ==="
fi

if [[ " $STAGES " == *" 2 "* ]]; then
  echo "=== 阶段 2：nomain 生成 ==="
  for s in $SEEDS; do
    for g in a b; do
      ad="runs/fn${s}_${g}_cpt/final/adapter"
      [ -e "$ad/adapter_config.json" ] || { echo "  缺少 $ad"; fail=1; continue; }
      gen "fn${s}_${g}_cpt" nomain "$ad" || { echo "  GEN_FAIL fn${s}_${g}_cpt nomain"; fail=1; }
    done
  done
  echo "=== STAGE2_DONE $(date +%H:%M:%S) fail=$fail ==="
fi

echo "=== FN_CHAIN_DONE $(date '+%F %T')  fail=$fail ==="
exit $fail

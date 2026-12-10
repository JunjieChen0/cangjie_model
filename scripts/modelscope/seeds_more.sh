#!/usr/bin/env bash
# 多种子 × 双 prompt 复现实验（预注册计划：SEEDS_PLAN.md）。
#
# 在原 4090 实例上运行，目录布局与 seed7.sh 相同（scripts/ 扁平、data/bench、runs/、logs/）。
#   阶段 0  环境冒烟：存档适配器重生成 HE 前 20 题，须与存档逐字一致（orig 与 nomain 各一组）
#   阶段 1  补齐 2×2：seed42 × nomain、seed7 × orig；参照 CPT / 基座 × nomain
#   阶段 2  新种子：每个种子 SFT A → 两种 prompt 生成 → SFT B → 两种 prompt 生成
# 超参与 seed7.sh / supervisor.sh 完全一致，只改 --seed。
# 输出：runs/cjb_<cond>_<orig|nm>_HE.jsonl；已完成的步骤会跳过，可断点重跑。
#
# 用法：
#   nohup bash scripts/seeds_more.sh > logs/seeds_more.log 2>&1 &
#   STAGES="0" / "0 1" / "2"、SEEDS="1 2 3" 可覆盖默认值
set -u

ROOT=${ROOT:-/root/autodl-tmp/cangjie}
SEEDS=${SEEDS:-"1 2 3"}
STAGES=${STAGES:-"0 1 2"}
M=$ROOT/models/qwen25-coder-7b
HE=data/bench/HumanEval_Cangjie.jsonl

cd "$ROOT" || exit 1
# shellcheck disable=SC1091
source venv/bin/activate
mkdir -p runs logs

for f in "$M/config.json" runs/cpt/final/adapter/adapter_config.json \
         runs/ab_a_cpt/final/adapter/adapter_config.json runs/ab_b_cpt/final/adapter/adapter_config.json \
         runs/s7_a_cpt/final/adapter/adapter_config.json runs/s7_b_cpt/final/adapter/adapter_config.json \
         data/ab_a/sft/sft_train.jsonl data/ab_b/sft/sft_train.jsonl "$HE" \
         scripts/train.py scripts/gen_cangjiebench.py; do
  [ -e "$f" ] || { echo "缺少 $f"; exit 1; }
done
grep -q -- '--prompt' scripts/gen_cangjiebench.py || { echo "gen_cangjiebench.py 不是带 --prompt 的新版本"; exit 1; }

has () { [ -s "$1" ] && [ "$(wc -l < "$1")" -ge "${2:-164}" ]; }

gen () {  # $1=cond  $2=orig|nomain  $3=adapter（空=基座）  [$4=limit]  [$5=输出路径]
  local cond="$1" p="$2" ad="$3" lim="${4:-0}" short
  short=$([ "$p" = nomain ] && echo nm || echo orig)
  local out="${5:-runs/cjb_${cond}_${short}_HE.jsonl}"
  if [ "$lim" = 0 ] && has "$out"; then echo "  [$cond/$short] 已有，跳过"; return 0; fi
  echo "=== [G] $cond × $p $(date +%H:%M:%S) ==="
  local extra=()
  [ -n "$ad" ] && extra=(--adapter "$ad")
  python scripts/gen_cangjiebench.py --model-path "$M" "${extra[@]}" --bench "$HE" \
    --prompt "$p" --limit "$lim" --out "$out" > "logs/$(basename "$out" .jsonl).log" 2>&1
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
  local tag="sd$1_$2_cpt"
  [ -e "runs/$tag/final/adapter/adapter_config.json" ] && { echo "  [$tag] 已训练，跳过"; return 0; }
  echo "=== [T] $tag $(date +%H:%M:%S) ==="
  python scripts/train.py --model-path "$M" --data-dir "data/ab_$2" --mode sft \
    --epochs 3 --max-len 1024 --batch-size 2 --grad-accum 4 --lr 2e-4 \
    --save-every 300 --log-every 50 --init-adapter runs/cpt/final \
    --seed "$1" --out-dir "runs/$tag" > "logs/$tag.log" 2>&1
}

echo "=== SEEDS_MORE START $(date '+%F %T')  stages: $STAGES  seeds: $SEEDS ==="
python -c "import torch,transformers,peft;print('torch',torch.__version__,'transformers',transformers.__version__,'peft',peft.__version__,torch.cuda.get_device_name(0))"
fail=0

if [[ " $STAGES " == *" 0 "* ]]; then
  echo "=== 阶段 0：环境冒烟 ==="
  gen ab_b_cpt orig   runs/ab_b_cpt/final/adapter 20 runs/smoke_ab_b_cpt_orig.jsonl || exit 1
  compare runs/cjb_ab_b_cpt_HE.jsonl runs/smoke_ab_b_cpt_orig.jsonl || { echo "SMOKE_FAIL orig"; exit 1; }
  gen s7_b_cpt nomain runs/s7_b_cpt/final/adapter 20 runs/smoke_s7_b_cpt_nm.jsonl || exit 1
  compare runs/cjb_s7_b_cpt_HE.jsonl runs/smoke_s7_b_cpt_nm.jsonl || { echo "SMOKE_FAIL nomain"; exit 1; }
  echo "=== SMOKE_OK $(date +%H:%M:%S) ==="
fi

if [[ " $STAGES " == *" 1 "* ]]; then
  echo "=== 阶段 1：补齐 2×2 与参照 ==="
  gen ab_a_cpt nomain runs/ab_a_cpt/final/adapter || fail=1
  gen ab_b_cpt nomain runs/ab_b_cpt/final/adapter || fail=1
  gen s7_a_cpt orig   runs/s7_a_cpt/final/adapter || fail=1
  gen s7_b_cpt orig   runs/s7_b_cpt/final/adapter || fail=1
  gen cpt      nomain runs/cpt/final/adapter      || fail=1
  gen base     nomain ""                          || fail=1
  echo "=== STAGE1_DONE $(date +%H:%M:%S) fail=$fail ==="
fi

if [[ " $STAGES " == *" 2 "* ]]; then
  echo "=== 阶段 2：新种子 ==="
  for s in $SEEDS; do
    for g in a b; do
      if train "$s" "$g"; then
        gen "sd${s}_${g}_cpt" orig   "runs/sd${s}_${g}_cpt/final/adapter" || fail=1
        gen "sd${s}_${g}_cpt" nomain "runs/sd${s}_${g}_cpt/final/adapter" || fail=1
      else
        echo "  TRAIN_FAIL sd${s}_${g}_cpt"; fail=1
      fi
    done
  done
  echo "=== STAGE2_DONE $(date +%H:%M:%S) fail=$fail ==="
fi

echo "=== SEEDS_MORE_DONE $(date '+%F %T')  fail=$fail ==="
exit $fail

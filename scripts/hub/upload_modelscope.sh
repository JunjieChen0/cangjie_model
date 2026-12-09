#!/usr/bin/env bash
# 把 9 个 LoRA 适配器与实验数据备份到魔搭（ModelScope）。
# 用法：
#   MS_TOKEN=xxx NS=你的魔搭用户名 bash hub/upload_modelscope.sh
# 可选：REPO（模型库名，默认 cangjie-coder-7b-lora）、DS（数据集库名，默认 cangjie-model-exp）
set -euo pipefail

: "${MS_TOKEN:?需要 MS_TOKEN（modelscope.cn 设置→访问令牌）}"
: "${NS:?需要 NS（魔搭用户名）}"
REPO=${REPO:-cangjie-coder-7b-lora}
DS=${DS:-cangjie-model-exp}
BASE_URL=${BASE_URL:-https://www.modelscope.cn}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CONDS=(cpt sft_old sftold_cpt ab_a_base ab_b_base ab_a_cpt ab_b_cpt s7_a_cpt s7_b_cpt)

ms () { modelscope "$@" --token "$MS_TOKEN" --endpoint "$BASE_URL" 2>&1 | tail -3; }

echo "=== 1. 建库（已存在则跳过）==="
modelscope create "$NS/$REPO" --repo_type model --visibility public --exist_ok \
  --license "Apache License 2.0" --base_model_id "Qwen/Qwen2.5-Coder-7B-Instruct" \
  --token "$MS_TOKEN" --endpoint "$BASE_URL" 2>&1 | tail -3 || true
modelscope create "$NS/$DS" --repo_type dataset --visibility public --exist_ok \
  --license "Apache License 2.0" --token "$MS_TOKEN" --endpoint "$BASE_URL" 2>&1 | tail -3 || true

echo "=== 2. 模型说明 ==="
modelscope upload "$NS/$REPO" "$ROOT/hub/MODEL_CARD.md" README.md \
  --token "$MS_TOKEN" --endpoint "$BASE_URL" --commit-message "add model card" 2>&1 | tail -2

echo "=== 3. 9 个适配器（改写基座路径后上传）==="
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
for c in "${CONDS[@]}"; do
  src="$ROOT/runs/$c/final/adapter"
  [ -d "$src" ] || { echo "跳过 $c：无 $src"; continue; }
  rm -rf "$STAGE/$c"; mkdir -p "$STAGE/$c"
  cp -a "$src/." "$STAGE/$c/"
  cp "$ROOT/hub/adapter_config.qwen.json" "$STAGE/$c/adapter_config.json"
  echo "--- $c $(du -sh "$STAGE/$c" | cut -f1)"
  modelscope upload "$NS/$REPO" "$STAGE/$c" "$c" --max-workers 4 \
    --token "$MS_TOKEN" --endpoint "$BASE_URL" \
    --commit-message "add $c adapter" 2>&1 | tail -2
done

echo "=== 4. 数据与评测结果 ==="
modelscope upload "$NS/$DS" "$ROOT" . --repo-type dataset --max-workers 4 \
  --exclude "runs" "corpus/raw" "_from4090" "hub" "cangjie-corpus.zip" "*.pyc" \
  --token "$MS_TOKEN" --endpoint "$BASE_URL" \
  --commit-message "archive data, results, report" 2>&1 | tail -3

echo "=== 5. 回读校验 ==="
VERIFY=$(mktemp -d)
modelscope download --model "$NS/$REPO" --local_dir "$VERIFY" cpt/adapter_model.safetensors \
  --token "$MS_TOKEN" --endpoint "$BASE_URL" 2>&1 | tail -1
LOCAL_SHA=$(sha256sum "$ROOT/runs/cpt/final/adapter/adapter_model.safetensors" | cut -d' ' -f1)
REMOTE_SHA=$(sha256sum "$VERIFY"/cpt/adapter_model.safetensors 2>/dev/null | cut -d' ' -f1)
echo "本地 $LOCAL_SHA"
echo "回读 $REMOTE_SHA"
[ "$LOCAL_SHA" = "$REMOTE_SHA" ] && echo "校验通过" || { echo "校验失败"; exit 1; }
rm -rf "$VERIFY"
echo "=== 完成 ==="

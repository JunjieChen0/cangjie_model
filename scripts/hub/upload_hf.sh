#!/usr/bin/env bash
# 把适配器与实验数据备份到 Hugging Face（需经代理，本机 7897）。
# 用法：HF_TOKEN=hf_xxx NS=你的HF用户名 bash hub/upload_hf.sh
set -euo pipefail

: "${HF_TOKEN:?需要 HF_TOKEN（huggingface.co/settings/tokens，write 权限）}"
: "${NS:?需要 NS（HF 用户名）}"
REPO=${REPO:-cangjie-coder-7b-lora}
DS=${DS:-cangjie-model-exp}
export HTTPS_PROXY=${HTTPS_PROXY:-http://127.0.0.1:7897}
export HTTP_PROXY=${HTTP_PROXY:-http://127.0.0.1:7897}
export NO_PROXY=localhost,127.0.0.1
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CONDS=(cpt sft_old sftold_cpt ab_a_base ab_b_base ab_a_cpt ab_b_cpt s7_a_cpt s7_b_cpt)

hfu () { HF_TOKEN="$HF_TOKEN" hf upload "$@" --token "$HF_TOKEN" 2>&1 | tail -2; }

echo "=== 1. 登录校验 ==="
HF_TOKEN="$HF_TOKEN" hf auth whoami 2>&1 | tail -2 || { echo "token 无效"; exit 1; }

echo "=== 2. 建库 ==="
hf repos create "$NS/$REPO" --repo-type model --exist-ok 2>&1 | tail -2 || true
hf repos create "$NS/$DS" --repo-type dataset --exist-ok 2>&1 | tail -2 || true

echo "=== 3. 模型说明 ==="
hfu "$NS/$REPO" "$ROOT/hub/MODEL_CARD.md" README.md --commit-message "add model card"

echo "=== 4. 9 个适配器（改写基座路径后上传）==="
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
for c in "${CONDS[@]}"; do
  src="$ROOT/runs/$c/final/adapter"
  [ -d "$src" ] || { echo "跳过 $c：无 $src"; continue; }
  rm -rf "$STAGE/$c"; mkdir -p "$STAGE/$c"
  cp -a "$src/." "$STAGE/$c/"
  cp "$ROOT/hub/adapter_config.qwen.json" "$STAGE/$c/adapter_config.json"
  echo "--- $c $(du -sh "$STAGE/$c" | cut -f1)"
  hfu "$NS/$REPO" "$STAGE/$c" "$c" --commit-message "add $c adapter"
done

echo "=== 5. 数据与评测结果 ==="
hfu "$NS/$DS" "$ROOT" . --repo-type dataset \
  --exclude "runs/**" "corpus/raw/**" "_from4090/**" "hub/**" "cangjie-corpus.zip" "*.pyc" \
  --commit-message "archive data, results, report"

echo "=== 6. 回读校验 ==="
VERIFY=$(mktemp -d)
HF_TOKEN="$HF_TOKEN" hf download "$NS/$REPO" cpt/adapter_model.safetensors --local-dir "$VERIFY" 2>&1 | tail -1
LOCAL_SHA=$(sha256sum "$ROOT/runs/cpt/final/adapter/adapter_model.safetensors" | cut -d' ' -f1)
REMOTE_SHA=$(sha256sum "$VERIFY/cpt/adapter_model.safetensors" 2>/dev/null | cut -d' ' -f1)
echo "本地 $LOCAL_SHA"; echo "回读 $REMOTE_SHA"
[ "$LOCAL_SHA" = "$REMOTE_SHA" ] && echo "校验通过" || { echo "校验失败"; exit 1; }
rm -rf "$VERIFY"
echo "=== 完成 ==="

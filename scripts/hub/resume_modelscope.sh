#!/usr/bin/env bash
# 续传实验数据到魔搭数据集库（分批提交，便于断点续传与进度可见）。
# 用法：MS_TOKEN=xxx NS=JunjieChen110 bash hub/resume_modelscope.sh
set -euo pipefail

: "${MS_TOKEN:?需要 MS_TOKEN}"
: "${NS:?需要 NS}"
DS=${DS:-cangjie-model-exp}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

up () {  # $1=本地路径 $2=仓库内路径
  echo "=== [$(date +%H:%M:%S)] $1 ($(du -sh "$1" | cut -f1)) ==="
  modelscope upload "$NS/$DS" "$1" "$2" --repo-type dataset --max-workers 4 \
    --token "$MS_TOKEN" --commit-message "archive $2" 2>&1 | tail -2
  echo "=== [$(date +%H:%M:%S)] done $2 ==="
}

up data data
up kaggle_dataset kaggle_dataset
up results results
up scripts scripts
for f in REPORT.md README.md MANIFEST.sha256 .gitignore .gitattributes; do
  modelscope upload "$NS/$DS" "$f" "$f" --repo-type dataset --token "$MS_TOKEN" \
    --commit-message "archive $f" 2>&1 | tail -1
done
echo "ALL_DONE $(date +%H:%M:%S)"

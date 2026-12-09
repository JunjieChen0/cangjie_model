#!/usr/bin/env bash
# Shallow-clone every public Cangjie source repository into corpus/raw.
set -u

RAW=/d/cangjie_model/corpus/raw
LOG=/d/cangjie_model/corpus/clone.log
: > "$LOG"

REPOS=(
  "cangjie_docs|https://gitcode.com/Cangjie/cangjie_docs.git"
  "cangjie_runtime|https://gitcode.com/Cangjie/cangjie_runtime.git"
  "cangjie_stdx|https://gitcode.com/Cangjie/cangjie_stdx.git"
  "CangjieCorpus|https://gitcode.com/Cangjie/CangjieCorpus.git"
  "tree-sitter-cangjie|https://gitcode.com/Cangjie-SIG/tree-sitter-cangjie.git"
  "cangjie_compiler|https://gitcode.com/Cangjie/cangjie_compiler.git"
  "waylau-book|https://github.com/waylau/cangjie-programming-language-tutorial.git"
  "cangjie-skills|https://github.com/wchiway/cangjie-skills.git"
)

for entry in "${REPOS[@]}"; do
  name="${entry%%|*}"
  url="${entry#*|}"
  if [ -d "$RAW/$name/.git" ]; then
    echo "SKIP $name (already present)" | tee -a "$LOG"
    continue
  fi
  start=$(date +%s)
  echo "START $name" | tee -a "$LOG"
  if git clone --depth 1 --single-branch "$url" "$RAW/$name" >>"$LOG" 2>&1; then
    end=$(date +%s)
    size=$(du -sm "$RAW/$name" 2>/dev/null | cut -f1)
    echo "DONE  $name  ${size}MB  $((end-start))s" | tee -a "$LOG"
  else
    echo "FAIL  $name" | tee -a "$LOG"
  fi
done

echo "ALL_CLONES_FINISHED" | tee -a "$LOG"

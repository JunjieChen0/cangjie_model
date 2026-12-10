#!/usr/bin/env bash
# 对一批 HumanEval 生成结果做原样 + 剥离 main() 两种口径评测（CPU，需 cjc 与 stdx）。
# 在评测目录运行，目录中需有 eval_cangjiebench.py、strip_main_eval.py、HumanEval_Cangjie.jsonl
# 以及 cjb_<tag>_HE.jsonl。产出 cjbres_<tag>_HE.jsonl 与 cjbres_stripped_<tag>_HE.jsonl。
#
# 用法：bash eval_tags.sh <tag> [<tag> ...]
#   STDX（stdx 根目录）/ STDX_EVAL（静态库目录）可覆盖；已评测的 tag 会跳过。
set -u
STDX=${STDX:-$HOME/cangjie-eval/linux_x86_64_llvm}   # strip_main_eval.py 用 stdx 根目录
STDX_EVAL=${STDX_EVAL:-$STDX/static/stdx}            # eval_cangjiebench.py 用静态库目录（与原评测一致）
# eval_cangjiebench.py 从环境继承运行时库路径；缺了会报 libcangjie-runtime.so 找不到
export CANGJIE_HOME=${CANGJIE_HOME:-/opt/cangjie/cangjie}
export LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-$STDX/dynamic/stdx:$CANGJIE_HOME/lib:$CANGJIE_HOME/runtime/lib/linux_x86_64_cjnative}
BENCH=HumanEval_Cangjie.jsonl
fail=0
for t in "$@"; do
  g="cjb_${t}_HE.jsonl"
  [ -s "$g" ] || { echo "缺少 $g"; fail=1; continue; }
  if [ ! -s "cjbres_${t}_HE.jsonl" ]; then
    python3 eval_cangjiebench.py --gen "$g" --bench "$BENCH" --out "cjbres_${t}_HE.jsonl" \
      --stdx-dir "$STDX_EVAL" > "logs_eval_${t}.log" 2>&1 || { echo "EVAL_FAIL $t"; fail=1; continue; }
  fi
  if [ ! -s "cjbres_stripped_${t}_HE.jsonl" ]; then
    python3 strip_main_eval.py --tags "$t" --bench "$BENCH" --stdx-dir "$STDX" \
      >> "logs_eval_${t}.log" 2>&1 || { echo "STRIP_FAIL $t"; fail=1; continue; }
  fi
  echo "OK $t"
done
exit $fail

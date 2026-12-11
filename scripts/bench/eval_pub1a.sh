#!/usr/bin/env bash
# 实验 1a 评分（MODELS_PLAN.md §4）：原样与剥离两种口径，同一评测器、同一环境，只差是否剥离 main()。
# 在评测目录运行，需有 eval_cangjiebench.py、strip_main_eval.py、strip_main_1a.py、HumanEval_Cangjie.jsonl
# 以及 cjb_pub_<tag>_HE.jsonl。产出 res_pub_<tag>_HE.jsonl、res_pub_<tag>_strip_HE.jsonl、count_pub_<tag>.json。
#
# 用法：bash eval_pub1a.sh <tag> [<tag> ...]     已有产出的步骤跳过
set -u
STDX=${STDX:-$HOME/cangjie-eval/linux_x86_64_llvm}
STDX_EVAL=${STDX_EVAL:-$STDX/static/stdx}      # 两种口径都用静态 stdx（与原样口径主结果一致）
export CANGJIE_HOME=${CANGJIE_HOME:-/opt/cangjie/cangjie}
CJC=${CJC:-$CANGJIE_HOME/bin/cjc}               # 显式传给评测器；其默认路径固定为 /opt/cangjie/cangjie/bin/cjc
export LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-$STDX/dynamic/stdx:$CANGJIE_HOME/lib:$CANGJIE_HOME/runtime/lib/linux_x86_64_cjnative}
BENCH=HumanEval_Cangjie.jsonl
fail=0
for t in "$@"; do
  g="cjb_pub_${t}_HE.jsonl"; s="cjb_pub_${t}_strip_HE.jsonl"
  ro="res_pub_${t}_HE.jsonl"; rs="res_pub_${t}_strip_HE.jsonl"; lg="logs_pub_${t}.log"
  [ -s "$g" ] || { echo "缺少 $g"; fail=1; continue; }
  [ -s "$s" ] || python3 strip_main_1a.py prep --gen "$g" --out "$s" >> "$lg" 2>&1 || { echo "PREP_FAIL $t"; fail=1; continue; }
  [ -s "$ro" ] || python3 eval_cangjiebench.py --gen "$g" --bench "$BENCH" --out "$ro" --stdx-dir "$STDX_EVAL" --cjc "$CJC" >> "$lg" 2>&1 \
    || { echo "EVAL_FAIL $t"; fail=1; continue; }
  [ -s "$rs" ] || python3 eval_cangjiebench.py --gen "$s" --bench "$BENCH" --out "$rs" --stdx-dir "$STDX_EVAL" --cjc "$CJC" >> "$lg" 2>&1 \
    || { echo "EVAL_STRIP_FAIL $t"; fail=1; continue; }
  python3 strip_main_1a.py count --gen "$g" --strip "$s" --res-orig "$ro" --res-strip "$rs" \
    --out "count_pub_${t}.json" >> "$lg" 2>&1 || { echo "COUNT_FAIL $t"; fail=1; continue; }
  echo "OK $t"
done
exit $fail

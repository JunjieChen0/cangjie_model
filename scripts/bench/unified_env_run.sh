#!/usr/bin/env bash
# 原样口径环境（同 eval_tags.sh），对剥离后程序做静态链接评测
set -u
STDX=$HOME/cangjie-eval/linux_x86_64_llvm
export CANGJIE_HOME=/opt/cangjie/cangjie
export LD_LIBRARY_PATH=$STDX/dynamic/stdx:$CANGJIE_HOME/lib:$CANGJIE_HOME/runtime/lib/linux_x86_64_cjnative
ls cjb_*_HE.jsonl | sed "s/^cjb_//;s/_HE.jsonl$//" | xargs -P 4 -I{} sh -c "python3 eval_cangjiebench.py --gen cjb_{}_HE.jsonl --bench HumanEval_Cangjie.jsonl --out res_{}_HE.jsonl --stdx-dir $STDX/static/stdx > log_{}.log 2>&1 || echo FAIL {}"
echo ALL_DONE

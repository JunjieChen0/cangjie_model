#!/usr/bin/env bash
# 魔搭 ModelScope 环境准备。
# 关键约束：只有 /mnt/workspace 持久化，所以 venv、模型、数据、checkpoint 全部放这里。
set -euo pipefail

WORK=/mnt/workspace/cangjie
mkdir -p "$WORK"/{models,data,runs,logs}
cd "$WORK"

echo "=== 1. 建 venv（继承镜像自带 torch，避免 pip 拉错后端）==="
if [ ! -d "$WORK/venv" ]; then
  python3 -m venv "$WORK/venv" --system-site-packages
fi
# shellcheck disable=SC1091
source "$WORK/venv/bin/activate"

echo "=== 2. 校验 torch 后端未被覆盖 ==="
python -c "
import torch
print('torch', torch.__version__, 'cuda', torch.version.cuda)
assert torch.cuda.is_available(), 'CUDA 不可用'
assert torch.cuda.is_bf16_supported(), 'A10 应支持 bf16'
print('GPU', torch.cuda.get_device_name(0))
print('显存 %.1f GB' % (torch.cuda.get_device_properties(0).total_memory / 1e9))
"

echo "=== 3. 补装缺失依赖（不动 torch / transformers / peft）==="
# peft 0.20 导入时会探测 transformer_engine（Hopper FP8 训练用），镜像里 cudnn 缺失会让它
# 抛 RuntimeError，而 peft 只捕获 ImportError，于是整个 import peft 失败。
# A10 跑 bf16 用不到它。注意：venv 里的 pip 无权卸载系统目录的包，必须直接删目录。
if python -c "import importlib.util,sys; sys.exit(0 if importlib.util.find_spec('transformer_engine') else 1)"; then
  echo "移除 transformer_engine（与缺失的 cudnn 冲突）"
  pip uninstall -y transformer_engine >/dev/null 2>&1 || true
  rm -rf /usr/local/lib/python3.12/site-packages/transformer_engine \
         /usr/local/lib/python3.12/site-packages/transformer_engine-*.dist-info
fi

python - <<'PY'
import importlib.util
need = []
for mod, pkg in [("modelscope", "modelscope"), ("datasets", "datasets"), ("safetensors", "safetensors")]:
    if importlib.util.find_spec(mod) is None:
        need.append(pkg)
print("缺失:", need or "无")
if need:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *need])
PY

echo "=== 3b. 校验 peft 可导入 ==="
python -c "from peft import LoraConfig, get_peft_model; print('peft 导入 OK')"

echo "=== 4. 下载 Qwen2.5-Coder-7B-Instruct（走 ModelScope，huggingface 不通）==="
if [ ! -f "$WORK/models/qwen25-coder-7b/config.json" ]; then
  python - <<'PY'
from modelscope import snapshot_download
p = snapshot_download(
    "Qwen/Qwen2.5-Coder-7B-Instruct",
    local_dir="/mnt/workspace/cangjie/models/qwen25-coder-7b",
)
print("下载到:", p)
PY
else
  echo "已存在，跳过"
fi

echo "=== 5. 汇总 ==="
du -sh "$WORK/models/qwen25-coder-7b" 2>/dev/null || true
df -h /mnt/workspace | tail -1
echo "完成。下一步：上传数据集到 $WORK/data，然后运行 train.py"

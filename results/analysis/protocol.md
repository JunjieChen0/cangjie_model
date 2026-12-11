# 协议信息汇总（导师意见 A5）

本文只摘录仓库内脚本和存档中的现有值，不含新实验。论文附录可以直接引用。

## 1. 评测提示（`scripts/bench/gen_cangjiebench.py`，`PROMPT_TMPL`）

本地模型与 1a 的 API 模型使用同一模板，以单轮 user 消息发送，不加 system 消息。
注意：本地 Qwen2.5 的 chat template 在没有 system 消息时，会自动插入其默认的 system 提示。

````text
下面是一段仓颉（Cangjie）代码骨架，函数体是空的。请补全它，使其通过测试。

```cangjie
{prompt}
```

要求：
- 输出**完整**的代码，包含所有 import 和完整的函数/类实现
- 保持函数签名和类结构不变
{extra}- 只输出代码，不要解释
````

`{extra}` 有两种取值：
- `orig`：空串。
- `nomain`：`- **不要输出 main 函数** —— 测试代码会自己提供 main，重复定义会导致编译失败`（末尾带换行）。

代码提取规则：取第一个 ```` ```cangjie ```` 或 ```` ```cj ```` 代码块（不区分大小写）；没有代码块时取全文。不做任何补救拼接。

## 2. 本地生成（Qwen2.5-Coder-7B-Instruct + LoRA）

| 项 | 值 |
|---|---|
| 解码 | 贪心（`do_sample=False`），`max_new_tokens=1024` |
| 精度 | bf16 |
| 每题样本数 | 1 |

## 3. 训练（`scripts/modelscope/train.py`，手写训练循环）

| 项 | CPT | SFT（A、B、Fn 同一配方） |
|---|---|---|
| 初始化 | 基座 | 从 CPT adapter 初始化（`--init-adapter runs/cpt/final`） |
| epoch | 2 | 3 |
| 切块 / 最大长度 | 1024 | 1024 |
| batch × 梯度累积 | 2 × 4 | 2 × 4 |
| 峰值学习率 | 2e-4 | 2e-4 |
| 调度 | 5% 线性 warmup，之后余弦衰减 | 同左 |
| 优化器 | AdamW（β=0.9/0.999，weight_decay=0），梯度裁剪 1.0 | 同左 |
| LoRA | r=16，α=32，dropout=0.05；作用于 q/k/v/o/gate/up/down_proj；LoRA 参数用 fp32 | 同左 |
| 种子 | — | 42、7、1、2、3（`random.seed` 与 `torch.manual_seed`；DataLoader 打乱） |

## 4. 1a API 生成（`scripts/bench/gen_api_models.py`）

统一参数：`reasoning_effort=low`，输出上限 16,384 token（OpenAI 用 `max_completion_tokens`，方舟用 `max_tokens`），
不传 temperature（各模型使用默认值，部分模型固定为 1），每题 1 个样本。
「low」档位在不同厂商的实现不同，只能视为各厂商自己定义的最低或较低思考档，不能当作跨模型等量的推理预算。

| 论文名称 | 请求模型 ID | 响应中的模型字段 | 渠道 | 截断条数 |
|---|---|---|---|---|
| gpt-6.2-astra | gpt-6.2-astra | gpt-6.2-astra | OpenAI Batch | 0 |
| gpt-6-luna | gpt-6-luna | gpt-6-luna | OpenAI | 0 |
| doubao-seed-2.1-pro | doubao-seed-2-1-pro-260915 | doubao-seed-2-1-pro | 方舟 | 0 |
| doubao-seed-2.1-lite | doubao-seed-2-1-lite-260915 | doubao-seed-2-1-lite | 方舟 | 0 |
| deepseek-v4-pro | deepseek-v4-pro-ga-260813 | deepseek-v4-pro | 方舟 | 0 |
| deepseek-v4-flash | deepseek-v4-flash-ga-260731 | deepseek-v4-flash-ga-260731 | 方舟 | 0 |
| glm-5.4 | glm-5-4-261123 | glm-5-4-261123 | 方舟 | 0 |
| glm-5.3-flash | glm-5-3-flash-260828 | glm-5-3-flash | 方舟 | 4 |
| kimi-k3.1-pro | kimi-k3-1-pro-261024 | kimi-k3.1-pro | 方舟 | 0 |
| deepseek-v4.1-flash（教师，补充） | deepseek-v4-1-flash-261017 | deepseek-v4-1-flash | 方舟 | 2 |

截断样本的核查见 `pub1a_notes.md`「补充核查：6 条截断响应」。

## 5. 评测器（`scripts/bench/eval_cangjiebench.py`）

- 环境：腾讯云，cjc 1.0.6，静态 stdx（`--import-path` 和 `-L` 都指向 `$STDX/static/stdx`）。
- 程序 = 生成代码 + 换行 + 基准 `test` 字段。`test` 字段恰好包含 1 个 `main()`。
- 编译超时 120 秒，运行超时 20 秒；退出码 0 判为通过。
- 剥离口径：用 `strip_main_eval.strip_main` 删除生成代码中的 `main` 定义，其他条件不变。环境变量见 `unified_env.md`。

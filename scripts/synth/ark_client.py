#!/usr/bin/env python3
"""火山方舟（OpenAI 兼容）客户端 + 连通性自测。

只用标准库 urllib，不依赖 openai 包。

环境变量：
  ARK_AGENT_PLAN_API_KEY   必填
  ARK_AGENT_PLAN_BASE_URL  默认 https://ark.cn-beijing.volces.com/api/plan/v3
  ARK_AGENT_PLAN_MODEL     默认 deepseek-v4-1-flash-261017

注意：Agent Plan 端点不支持 ark-code-latest 这类别名，必须传具体模型 ID。
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "https://ark.cn-beijing.volces.com/api/plan/v3"
DEFAULT_MODEL = "deepseek-v4-1-flash-261017"


class ArkError(RuntimeError):
    pass


def cfg() -> tuple[str, str, str]:
    key = os.environ.get("ARK_AGENT_PLAN_API_KEY", "").strip()
    base = os.environ.get("ARK_AGENT_PLAN_BASE_URL", DEFAULT_BASE).rstrip("/")
    model = os.environ.get("ARK_AGENT_PLAN_MODEL", DEFAULT_MODEL).strip()
    if not key:
        raise ArkError("未设置 ARK_AGENT_PLAN_API_KEY")
    return key, base, model


def chat(messages: list[dict], *, temperature: float = 0.7,
         max_tokens: int = 4096, retries: int = 3,
         model: str | None = None, thinking: bool = False) -> dict:
    """调用方舟 chat/completions。

    thinking=False 时显式关闭推理模式。deepseek-v4-1-flash 默认会先思考，
    思考 token 也算进 completion_tokens，max_tokens 太小会在输出正文前就被截断
    （content 为空、reasoning_content 有内容、finish_reason=length）。
    数据合成不需要推理过程，关掉能省下大部分 token。
    """
    key, base, default_model = cfg()
    url = f"{base}/chat/completions"
    payload = {
        "model": model or default_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if not thinking:
        payload["thinking"] = {"type": "disabled"}
    body = json.dumps(payload).encode("utf-8")

    last: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:600]
            last = ArkError(f"HTTP {e.code}: {detail}")
            if e.code in (400, 401, 403, 404):
                raise last  # 重试无意义
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = ArkError(f"网络错误: {e}")
        if attempt < retries - 1:
            time.sleep(2 * (attempt + 1))
    raise last or ArkError("未知错误")


def extract_text(resp: dict) -> str:
    try:
        msg = resp["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return ""
    content = msg.get("content") or ""
    if not content and msg.get("reasoning_content"):
        # 思考模式吃光了 max_tokens，正文没输出
        raise ArkError(
            "模型只返回了 reasoning_content，content 为空。"
            "说明 max_tokens 太小或在思考阶段就被截断；"
            "请加大 max_tokens 或关闭 thinking。"
        )
    return content


# ---------------------------------------------------------------- 自测

SYNTH_PROMPT = """你是仓颉（Cangjie）编程语言专家。下面是官方标准库 API 文档：

<doc>
package: std.collection
class ArrayDeque<T> <: Deque<T> {
    public init()
    public init(capacity: Int64)
}
功能：ArrayDeque 是双端队列实现类，可以在两端插入和删除元素。
</doc>

请编写一个完整的仓颉程序，演示 ArrayDeque 的基本用法。

要求：
1. 必须包含 main 函数
2. 必须 import 正确的包
3. 只输出代码，用 ```cangjie 包裹
4. 程序必须能被 cjc 编译并运行
"""


def main() -> int:
    try:
        key, base, model = cfg()
    except ArkError as e:
        print(f"配置错误: {e}", file=sys.stderr)
        print("\n请先设置：", file=sys.stderr)
        print('  export ARK_AGENT_PLAN_API_KEY="你的密钥"', file=sys.stderr)
        return 2

    print(f"base_url : {base}")
    print(f"model    : {model}")
    print(f"api_key  : {key[:8]}...{key[-4:]}（长度 {len(key)}）")
    print()

    print("=== 测试 1：最小连通性 ===")
    t0 = time.time()
    try:
        r = chat([{"role": "user", "content": "只回复 OK 两个字母"}],
                 max_tokens=16, retries=1)
    except ArkError as e:
        print(f"失败: {e}")
        return 1
    txt = extract_text(r).strip()
    usage = r.get("usage", {})
    print(f"响应: {txt!r}  耗时 {time.time()-t0:.1f}s")
    print(f"token: prompt={usage.get('prompt_tokens')} "
          f"completion={usage.get('completion_tokens')}")
    if not txt:
        print("警告：响应内容为空")
        return 1

    print("\n=== 测试 2：仓颉代码合成（带 API 文档上下文）===")
    t0 = time.time()
    try:
        r = chat([{"role": "user", "content": SYNTH_PROMPT}],
                 temperature=0.3, max_tokens=1200, retries=2)
    except ArkError as e:
        print(f"失败: {e}")
        return 1
    code = extract_text(r)
    usage = r.get("usage", {})
    print(f"耗时 {time.time()-t0:.1f}s  "
          f"prompt={usage.get('prompt_tokens')} "
          f"completion={usage.get('completion_tokens')}")
    print("--- 生成内容 ---")
    print(code[:1200])

    has_main = "main(" in code
    has_import = "import std." in code
    print(f"\n包含 main( : {has_main}")
    print(f"包含 import std. : {has_import}")
    print("\n链路可用" if (has_main and has_import) else "\n链路通，但输出格式需调整")
    return 0


if __name__ == "__main__":
    sys.exit(main())

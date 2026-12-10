#!/usr/bin/env python3
"""公开模型在 HumanEval-Cangjie 上的生成（实验 1a，口径见 MODELS_PLAN.md §3）。

三种调用方式：
  run            逐条调用（方舟全部模型；OpenAI 冒烟）。支持断点续跑、OpenAI 花费上限。
  batch-prepare  生成 OpenAI Batch 请求文件（jsonl）；可跳过已完成的题、每批限量（分批提交）。
  batch-submit   估算费用、上传并提交 Batch；估算超出剩余预算则拒绝。
  batch-status   查询 Batch 状态。
  batch-collect  下载 Batch 结果，转成与 run 相同的记录格式。
  spent          汇总输出文件的已完成题数、花费与平均输出 token（只读，用于分批门槛）。

prompt 直接从 gen_cangjiebench.py 源码读取（该文件顶层导入 torch，不能 import），
保证与主结果所用 orig 文本逐字一致；代码提取复用 eval_cangjiebench.extract_code。

环境变量：方舟 ARK_AGENT_PLAN_API_KEY（见 scripts/synth/ark_client.py）；OpenAI OPENAI_API_KEY。
"""

from __future__ import annotations

import argparse
import ast
import http.client
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "synth"))

from eval_cangjiebench import extract_code  # noqa: E402

OPENAI_BASE = "https://api.openai.com/v1"
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRIES = 3
TIMEOUT_S = 600

# 每百万 token 的美元价格（OpenAI 定价页，2026-12-10）；batch 为标准价五折
PRICES = {
    "gpt-6.2-astra": (8.00, 40.00),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6-luna": (0.10, 0.50),
}
BATCH_FACTOR = 0.5


class FatalHTTP(RuntimeError):
    """不该重试的错误（4xx，429 除外）：停下排查。"""


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- prompt

def load_prompt_constants() -> tuple[str, dict]:
    src = (HERE / "gen_cangjiebench.py").read_text(encoding="utf-8")
    consts = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in ("PROMPT_TMPL", "PROMPT_EXTRA"):
                consts[name] = ast.literal_eval(node.value)
    return consts["PROMPT_TMPL"], consts["PROMPT_EXTRA"]


def build_messages(skeleton: str, variant: str) -> list[dict]:
    tmpl, extra = load_prompt_constants()
    return [{"role": "user", "content": tmpl.format(prompt=skeleton, extra=extra[variant])}]


def load_bench(path: str, limit: int | None) -> list[dict]:
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return rows[:limit] if limit else rows


# ---------------------------------------------------------------- HTTP

def provider_cfg(provider: str) -> tuple[str, str]:
    if provider == "ark":
        from ark_client import cfg
        key, base, _ = cfg()
        return key, base
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("未设置 OPENAI_API_KEY")
    return key, os.environ.get("OPENAI_BASE_URL", OPENAI_BASE).rstrip("/")


def http(method: str, url: str, key: str, body: bytes | None = None,
         ctype: str = "application/json") -> bytes:
    """带重试的请求：网络错误、429、5xx 重试；其余 4xx 抛 FatalHTTP。"""
    last: Exception | None = None
    for attempt in range(MAX_RETRIES):
        req = urllib.request.Request(url, data=body, method=method, headers={
            "Authorization": f"Bearer {key}", "Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:800]
            if e.code not in RETRY_STATUS:
                raise FatalHTTP(f"HTTP {e.code}: {detail}") from e
            last = RuntimeError(f"HTTP {e.code}: {detail}")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
            last = RuntimeError(f"网络错误: {e}")
        if attempt < MAX_RETRIES - 1:
            time.sleep(5 * (attempt + 1))
    raise last or RuntimeError("未知错误")


def request_body(provider: str, model: str, messages: list[dict],
                 max_tokens: int, effort: str) -> dict:
    """§3：不传 temperature；思考统一 reasoning_effort。"""
    body = {"model": model, "messages": messages, "reasoning_effort": effort}
    # OpenAI 推理模型用 max_completion_tokens；方舟用 max_tokens
    body["max_completion_tokens" if provider == "openai" else "max_tokens"] = max_tokens
    return body


# ---------------------------------------------------------------- 记录

def cost_usd(model: str, usage: dict, batch: bool) -> float | None:
    if model not in PRICES or not usage:
        return None
    pin, pout = PRICES[model]
    c = (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6
    return round(c * (BATCH_FACTOR if batch else 1.0), 6)


def to_record(rid: str, provider: str, model: str, mode: str, variant: str,
              effort: str, resp: dict) -> dict:
    """§3：只用 content 评分；截断或空 content 记失败（generated_code 为空）。"""
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    content = msg.get("content") or ""
    finish = choice.get("finish_reason")
    if finish == "length":
        status = "truncated"
    elif not content.strip():
        status = "empty"
    else:
        status = "ok"
    usage = resp.get("usage") or {}
    ok = status == "ok"
    # 失败记录的 raw_output 也置空：eval_cangjiebench 在 generated_code 为空时会回退到
    # extract_code(raw_output)，而 strip_main_eval 不回退；两者都置空才能保证两种口径都判失败。
    return {
        "id": rid, "provider": provider, "model": model, "mode": mode,
        "prompt_variant": variant, "reasoning_effort": effort,
        "resp_model": resp.get("model"),
        "raw_output": content if ok else "",
        "failed_content": None if ok else content,
        "reasoning_content": msg.get("reasoning_content"),
        "generated_code": extract_code(content) if ok else "",
        "finish_reason": finish, "status": status, "usage": usage,
        "cost_usd": cost_usd(model, usage, mode == "batch"),
        "ts": now_utc(),
    }


def read_done(out: Path) -> tuple[set, float]:
    done, spent = set(), 0.0
    if out.exists():
        for line in open(out, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                done.add(r["id"])
                spent += r.get("cost_usd") or 0.0
    return done, spent


# ---------------------------------------------------------------- run

def cmd_run(a: argparse.Namespace) -> int:
    key, base = provider_cfg(a.provider)
    rows = load_bench(a.bench, a.limit)
    out = Path(a.out)
    done, spent = read_done(out)
    todo = [r for r in rows if r["id"] not in done]
    log(f"{a.model}: 共 {len(rows)} 题，已完成 {len(done)}，待做 {len(todo)}；已花费 ${spent:.4f}")
    if a.provider == "openai" and a.model not in PRICES:
        raise SystemExit(f"{a.model} 不在价格表 PRICES 中，无法执行花费上限")

    lock = threading.Lock()
    state = {"spent": spent, "stop": None}

    def one(r: dict) -> None:
        with lock:
            if state["stop"]:
                return
            if a.provider == "openai" and state["spent"] >= a.max_usd:
                state["stop"] = f"花费达到上限 ${a.max_usd}"
                return
        body = request_body(a.provider, a.model, build_messages(r["prompt"], a.variant),
                            a.max_tokens, a.effort)
        try:
            raw = http("POST", f"{base}/chat/completions", key,
                       json.dumps(body).encode("utf-8"))
            resp = json.loads(raw)
        except FatalHTTP as e:
            with lock:
                state["stop"] = f"{r['id']} {e}"
            return
        except (RuntimeError, ValueError) as e:
            log(f"{r['id']} 失败，未写入（续跑时会重做）：{e}")
            return
        rec = to_record(r["id"], a.provider, a.model, "standard", a.variant, a.effort, resp)
        with lock:
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            state["spent"] += rec["cost_usd"] or 0.0
            log(f"{r['id']} {rec['status']} resp_model={rec['resp_model']} "
                f"out_tok={rec['usage'].get('completion_tokens')} 累计 ${state['spent']:.4f}")

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(one, todo))

    done, spent = read_done(out)
    log(f"结束：已完成 {len(done)}/{len(rows)}，未完成 {len(rows) - len(done)}，花费 ${spent:.4f}")
    if state["stop"]:
        log(f"已停止：{state['stop']}")
        return 2
    return 0 if len(done) == len(rows) else 1


# ---------------------------------------------------------------- batch

def cmd_batch_prepare(a: argparse.Namespace) -> int:
    rows = load_bench(a.bench, a.limit)
    if a.done_out:
        done, _ = read_done(Path(a.done_out))
        rows = [r for r in rows if r["id"] not in done]
    if a.max_n:
        rows = rows[:a.max_n]
    if not rows:
        log("没有待做的题，不写请求文件。")
        return 1
    with open(a.requests, "w", encoding="utf-8") as f:
        for r in rows:
            body = request_body("openai", a.model, build_messages(r["prompt"], a.variant),
                                a.max_tokens, a.effort)
            # Batch 要求 custom_id 为字符串；基准 id 是整数，collect 时按基准映射回原值
            f.write(json.dumps({"custom_id": str(r["id"]), "method": "POST",
                                "url": "/v1/chat/completions", "body": body},
                               ensure_ascii=False) + "\n")
    log(f"写出 {len(rows)} 条请求 -> {a.requests}")
    return 0


def multipart(fields: dict, filename: str, data: bytes) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
             for k, v in fields.items()]
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; '
                 f'filename="{filename}"\r\nContent-Type: application/jsonl\r\n\r\n'.encode()
                 + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={b}"


def cmd_batch_submit(a: argparse.Namespace) -> int:
    reqs = [json.loads(l) for l in open(a.requests, encoding="utf-8") if l.strip()]
    models = {r["body"]["model"] for r in reqs}
    if len(models) != 1 or next(iter(models)) not in PRICES:
        raise SystemExit(f"请求文件须只含一个价格表内的模型，实际：{models}")
    model = next(iter(models))
    pin, pout = PRICES[model]
    est = len(reqs) * (a.est_in_tokens * pin + a.est_out_tokens * pout) / 1e6 * BATCH_FACTOR
    log(f"{model} × {len(reqs)} 条，按均值输入 {a.est_in_tokens} / 输出 {a.est_out_tokens} "
        f"估算 Batch 费用 ${est:.2f}；剩余预算 ${a.budget_usd:.2f}")
    if est > a.budget_usd:
        log("估算超出剩余预算，不提交。")
        return 2
    key, base = provider_cfg("openai")
    body, ctype = multipart({"purpose": "batch"}, Path(a.requests).name,
                            Path(a.requests).read_bytes())
    f = json.loads(http("POST", f"{base}/files", key, body, ctype))
    b = json.loads(http("POST", f"{base}/batches", key, json.dumps({
        "input_file_id": f["id"], "endpoint": "/v1/chat/completions",
        "completion_window": "24h"}).encode("utf-8")))
    state = {"model": model, "variant": a.variant, "effort": a.effort,
             "input_file_id": f["id"], "batch_id": b["id"], "submitted": now_utc(),
             "n_requests": len(reqs), "custom_ids": [r["custom_id"] for r in reqs],
             "est_usd": round(est, 4)}
    Path(a.state).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"已提交 batch {b['id']}，状态 {b.get('status')}；状态文件 {a.state}")
    return 0


def get_batch(state: dict) -> dict:
    key, base = provider_cfg("openai")
    return json.loads(http("GET", f"{base}/batches/{state['batch_id']}", key))


def cmd_batch_status(a: argparse.Namespace) -> int:
    b = get_batch(json.loads(Path(a.state).read_text(encoding="utf-8")))
    log(f"{b['id']} status={b.get('status')} counts={b.get('request_counts')}")
    return 0


def cmd_batch_collect(a: argparse.Namespace) -> int:
    state = json.loads(Path(a.state).read_text(encoding="utf-8"))
    b = get_batch(state)
    if b.get("status") != "completed":
        log(f"batch 未完成：status={b.get('status')}")
        return 1
    key, base = provider_cfg("openai")
    lines = []
    for fid_key in ("output_file_id", "error_file_id"):
        if b.get(fid_key):
            txt = http("GET", f"{base}/files/{b[fid_key]}/content", key).decode("utf-8")
            lines += [json.loads(l) for l in txt.splitlines() if l.strip()]
    id_map = {str(r["id"]): r["id"] for r in load_bench(a.bench, None)}
    out = Path(a.out)
    done, _ = read_done(out)
    n_ok = n_err = 0
    with open(out, "a", encoding="utf-8") as f:
        for item in lines:
            rid = id_map[item["custom_id"]]
            resp = item.get("response") or {}
            if rid in done:
                continue
            if resp.get("status_code") != 200:
                n_err += 1
                log(f"{rid} 失败：{item.get('error') or resp}")
                continue
            rec = to_record(rid, "openai", state["model"], "batch", state["variant"],
                            state["effort"], resp["body"])
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            done.add(rid)
            n_ok += 1
    done, spent = read_done(out)
    # 分批提交时多个 batch 写同一输出文件：只按本批的题号判断是否收齐
    mine = {id_map[c] for c in state["custom_ids"]}
    n_mine = len(mine & done)
    log(f"写入 {n_ok} 条，失败 {n_err} 条；本批 {n_mine}/{len(mine)}，"
        f"文件共 {len(done)} 条，累计花费 ${spent:.4f}")
    return 0 if n_mine == len(mine) else 1


def cmd_spent(a: argparse.Namespace) -> int:
    out = Path(a.out)
    recs = [json.loads(l) for l in open(out, encoding="utf-8") if l.strip()] if out.exists() else []
    spent = sum(r.get("cost_usd") or 0.0 for r in recs)
    outs = [(r.get("usage") or {}).get("completion_tokens") or 0 for r in recs]
    mean = sum(outs) / len(outs) if outs else 0.0
    status = {s: sum(r["status"] == s for r in recs) for s in ("ok", "truncated", "empty")}
    log(f"{a.out}：{len(recs)} 条，状态 {status}，花费 ${spent:.4f}，平均输出 {mean:.0f} token")
    return 0


# ---------------------------------------------------------------- CLI

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def gen_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--model", required=True)
        p.add_argument("--bench", required=True, help="HumanEval_Cangjie.jsonl")
        p.add_argument("--limit", type=int, help="只取前 N 题（冒烟用）")
        p.add_argument("--variant", default="orig", choices=["orig", "nomain"])
        p.add_argument("--effort", default="low")
        p.add_argument("--max-tokens", type=int, default=16384)

    p = sub.add_parser("run")
    gen_args(p)
    p.add_argument("--provider", required=True, choices=["ark", "openai"])
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=4,
                   help="并发数；花费上限在发请求前检查，最多超出 workers−1 条在途请求的费用")
    p.add_argument("--max-usd", type=float, default=10.0, help="OpenAI 累计花费上限")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("batch-prepare")
    gen_args(p)
    p.add_argument("--requests", required=True)
    p.add_argument("--done-out", help="跳过该输出文件中已完成的题（分批提交、补跑用）")
    p.add_argument("--max-n", type=int, help="本批最多取 N 题")
    p.set_defaults(fn=cmd_batch_prepare)

    p = sub.add_parser("batch-submit")
    p.add_argument("--requests", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--variant", default="orig")
    p.add_argument("--effort", default="low")
    p.add_argument("--est-in-tokens", type=float, default=300)
    p.add_argument("--est-out-tokens", type=float, required=True, help="冒烟实测的平均输出 token")
    p.add_argument("--budget-usd", type=float, required=True, help="剩余预算（$10 − 已花费）")
    p.set_defaults(fn=cmd_batch_submit)

    p = sub.add_parser("batch-status")
    p.add_argument("--state", required=True)
    p.set_defaults(fn=cmd_batch_status)

    p = sub.add_parser("batch-collect")
    p.add_argument("--state", required=True)
    p.add_argument("--bench", required=True, help="用于把 custom_id 映射回原始 id")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_batch_collect)

    p = sub.add_parser("spent")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_spent)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())

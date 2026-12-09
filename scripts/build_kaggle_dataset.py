#!/usr/bin/env python3
"""Build the Kaggle-uploadable dataset package.

Produces three artefacts under kaggle_dataset/:
  cpt/cpt_corpus.jsonl       plain text for continued pretraining
  sft/sft_train.jsonl        instruction pairs derived from doc samples
  sft/sft_eval.jsonl
  benchmark/cangjie_eval.jsonl   held-out execution-based benchmark

Decontamination: a benchmark sample's source file is dropped from the CPT
corpus, and any other file whose text contains that sample's code is dropped
too. This catches the CangjieCorpus and std_en copies of the same example,
which exact-path exclusion would miss.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "corpus" / "raw"
OUT = ROOT / "kaggle_dataset"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKIP_DIRS = {".git", ".github", ".idea", ".vscode", "node_modules", "__pycache__"}
FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)[ \t]*$")
CJ_LANGS = {"cangjie", "cj", "cangjie-lang", "cjnative"}
OUT_LANGS = {"text", "plaintext", "output", "console"}
WS = re.compile(r"\s+")

N_BENCHMARK = 100

CPT_SOURCES = [
    ("cangjie_runtime", "stdlib/", ".cj", "code"),
    ("cangjie_stdx", "src/", ".cj", "code"),
    ("cangjie_compiler", "unittests/", ".cj", "code"),
    ("cangjie_docs", "docs/dev-guide/source_zh_cn/", ".md", "doc"),
    ("cangjie_docs", "docs/tools/source_zh_cn/", ".md", "doc"),
    ("cangjie_runtime", "stdlib/doc/libs/std/", ".md", "doc"),
    ("cangjie_stdx", "doc/libs_stdx/", ".md", "doc"),
    ("CangjieCorpus", "ohos/zh-cn/", ".md", "doc"),
]

PROMPT_TEMPLATE = (
    "下面是一段仓颉（Cangjie）编程语言的任务说明，请写出完整的仓颉代码。\n\n"
    "任务：{title}\n\n"
    "说明：\n{context}\n\n"
    "要求：代码必须包含 main 函数，能够被 cjc 编译并运行。\n"
    "请只输出代码，不要解释。"
)


def make_prompt(s: dict) -> str:
    ctx = s.get("context") or "（无额外说明）"
    return PROMPT_TEMPLATE.format(title=s["title"] or "实现该示例", context=ctx)


def read_text(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        try:
            return p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None


def norm(s: str) -> str:
    return WS.sub(" ", s).strip()


def parse_blocks(text: str):
    blocks = []
    in_block = False
    lang = ""
    buf: list[str] = []
    for line in text.splitlines():
        m = FENCE.match(line)
        if m:
            if in_block:
                blocks.append((lang, "\n".join(buf)))
                in_block = False
                buf = []
            else:
                in_block = True
                lang = (m.group(1) or "").lower()
            continue
        if in_block:
            buf.append(line)
    if in_block:
        blocks.append((lang, "\n".join(buf)))
    return blocks


def title_of(text: str) -> str:
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip()
    return ""


def prose_before_code(text: str) -> str:
    """Task context: everything between the H1 title and the first code fence."""
    lines = text.splitlines()
    start = 0
    for i, ln in enumerate(lines):
        if ln.strip().startswith("# "):
            start = i + 1
            break
    buf = []
    for ln in lines[start:]:
        if FENCE.match(ln):
            break
        s = ln.strip()
        if not s or s.startswith("<!--"):
            continue
        buf.append(s)
    return "\n".join(buf).strip()


NONDET_PATTERNS = {
    "process_id": r"进程\s*ID|PID|进程名|进程命令",
    "time_date": r"\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}|时间|日期|timestamp",
    "random": r"random|随机",
    "memory_addr": r"0x[0-9a-fA-F]{6,}",
    "thread_id": r"线程\s*ID|thread\s*id",
}
PLATFORM_PATTERN = r"不支持\s*Windows|仅支持\s*(Linux|macOS)|不支持.*平台"


def nondet_reasons(sample: dict) -> list[str]:
    blob = sample["expected"] + "\n" + sample["code"]
    return [name for name, pat in NONDET_PATTERNS.items() if re.search(pat, blob, re.I)]


def platform_restricted(sample: dict) -> bool:
    blob = (sample.get("context") or "") + "\n" + sample["code"]
    return bool(re.search(PLATFORM_PATTERN, blob, re.I))


def collect_samples():
    """Return Chinese-source runnable samples, deduplicated by code.

    A sample qualifies only if its ```cangjie block declares a `main(`
    entry point. Without this filter roughly half the candidates are bare API
    signatures or illustrative fragments from reference docs, which cannot be
    compiled or scored by execution.
    """
    seen: dict[str, dict] = {}
    for repo in sorted(p for p in RAW.iterdir() if p.is_dir()):
        for p in repo.rglob("*.md"):
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            rel = str(p.relative_to(repo)).replace("\\", "/")
            if "/std_en/" in f"/{rel}" or "/source_en/" in f"/{rel}":
                continue
            text = read_text(p)
            if text is None:
                continue
            blocks = parse_blocks(text)
            cj = [b for l, b in blocks if l in CJ_LANGS and b.strip()]
            outs = [b for l, b in blocks if l in OUT_LANGS and b.strip()]
            if not cj or not outs:
                continue
            code = cj[0].strip()
            if not re.search(r"\bmain\s*\(", code):
                continue
            key = hashlib.sha256(norm(code).encode("utf-8")).hexdigest()
            if key in seen:
                continue
            seen[key] = {
                "key": key,
                "repo": repo.name,
                "path": rel,
                "abs": str(p),
                "title": title_of(text),
                "context": prose_before_code(text),
                "code": code,
                "expected": outs[0].strip(),
            }
    return [seen[k] for k in sorted(seen)]


def main() -> int:
    samples = collect_samples()
    if len(samples) < N_BENCHMARK + 50:
        print(f"too few samples: {len(samples)}", file=sys.stderr)
        return 1

    # Deterministic split: sorted by content hash, first N go to the benchmark.
    bench = samples[:N_BENCHMARK]
    rest = samples[N_BENCHMARK:]

    # Decontamination set: normalized benchmark code strings.
    bench_norm = [norm(s["code"]) for s in bench]
    bench_files = {s["abs"] for s in bench}

    for d in ("cpt", "sft", "benchmark"):
        (OUT / d).mkdir(parents=True, exist_ok=True)

    # --- benchmark ---
    with (OUT / "benchmark" / "cangjie_eval.jsonl").open("w", encoding="utf-8") as f:
        for i, s in enumerate(bench):
            f.write(
                json.dumps(
                    {
                        "id": f"cj-{i:04d}",
                        "title": s["title"],
                        "prompt": make_prompt(s),
                        "reference_code": s["code"],
                        "expected_stdout": s["expected"],
                        "deterministic": not nondet_reasons(s),
                        "nondet_reasons": nondet_reasons(s),
                        "platform_restricted": platform_restricted(s),
                        "source_repo": s["repo"],
                        "source_path": s["path"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    # --- sft ---
    def write_sft(path: Path, items: list[dict]) -> None:
        with path.open("w", encoding="utf-8") as f:
            for s in items:
                f.write(
                    json.dumps(
                        {
                            "instruction": make_prompt(s),
                            "output": s["code"],
                            "source_repo": s["repo"],
                            "source_path": s["path"],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

    n_eval = max(20, len(rest) // 10)
    write_sft(OUT / "sft" / "sft_eval.jsonl", rest[:n_eval])
    write_sft(OUT / "sft" / "sft_train.jsonl", rest[n_eval:])

    # --- cpt ---
    kept = dropped_contaminated = dropped_benchfile = 0
    with (OUT / "cpt" / "cpt_corpus.jsonl").open("w", encoding="utf-8") as f:
        for repo, prefix, ext, kind in CPT_SOURCES:
            root = RAW / repo
            if not root.is_dir():
                continue
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
                for fn in filenames:
                    p = Path(dirpath) / fn
                    if p.suffix.lower() != ext:
                        continue
                    rel = str(p.relative_to(root)).replace("\\", "/")
                    if prefix and not rel.startswith(prefix):
                        continue
                    if str(p) in bench_files:
                        dropped_benchfile += 1
                        continue
                    text = read_text(p)
                    if text is None or not text.strip():
                        continue
                    ntext = norm(text)
                    if any(b and b in ntext for b in bench_norm):
                        dropped_contaminated += 1
                        continue
                    f.write(
                        json.dumps(
                            {
                                "text": text,
                                "source_repo": repo,
                                "source_path": rel,
                                "kind": kind,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    kept += 1

    size_mb = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6

    n_nondet = sum(1 for s in bench if nondet_reasons(s))
    n_plat = sum(1 for s in bench if platform_restricted(s))
    readme = f"""# Cangjie 训练数据包

由 `scripts/build_kaggle_dataset.py` 生成，全部为实测数据。

## 署名（CC BY 4.0 要求）

本数据集派生自以下公开仓库，保留原始授权：

| 来源仓库 | 授权 | 用途 |
|---|---|---|
| [Cangjie/cangjie_runtime](https://gitcode.com/Cangjie/cangjie_runtime) | Apache-2.0 | stdlib 源码与标准库 API 文档 |
| [Cangjie/cangjie_stdx](https://gitcode.com/Cangjie/cangjie_stdx) | Apache-2.0 | stdx 源码与 API 文档 |
| [Cangjie/cangjie_compiler](https://gitcode.com/Cangjie/cangjie_compiler) | Apache-2.0 | 编译器单元测试 |
| [Cangjie/cangjie_docs](https://gitcode.com/Cangjie/cangjie_docs) | CC BY 4.0 | 语言开发指南、工具文档 |
| [Cangjie/CangjieCorpus](https://gitcode.com/Cangjie/CangjieCorpus) | CC BY 4.0 | 鸿蒙 API 文档 |

## 文件

| 文件 | 记录数 | 说明 |
|---|---|---|
| `cpt/cpt_corpus.jsonl` | {kept:,} | 继续预训练语料，每行一个源文件 |
| `sft/sft_train.jsonl` | {len(rest) - n_eval:,} | 指令微调训练集 |
| `sft/sft_eval.jsonl` | {n_eval:,} | 指令微调验证集 |
| `benchmark/cangjie_eval.jsonl` | {len(bench):,} | 留出评测集，含期望 stdout |

## 评测集构成

评测项必须包含 `main()` 入口，否则无法用执行结果判定。未加此过滤前，
候选样例里约一半是 API 签名或说明性代码片段。

| 属性 | 条数 |
|---|---|
| 总数 | {len(bench)} |
| 输出确定性 | {len(bench) - n_nondet} |
| 输出非确定性（PID/时间/随机/地址） | {n_nondet} |
| 平台受限（Linux/macOS 专属） | {n_plat} |

`deterministic=false` 的条目在算 pass@1 时应单独统计或做输出归一化，
否则会把「输出正确但含可变值」误判为失败。

## 去污染

评测集 {len(bench)} 条样本的源文件已从 CPT 语料中剔除（{dropped_benchfile} 个文件），
另有 {dropped_contaminated} 个文件因正文包含评测样本代码而被剔除。

## 用法

在 Kaggle Notebook 中把本数据集挂载到 `/kaggle/input/`，然后：

```python
import json
rows = [json.loads(l) for l in open("/kaggle/input/cangjie/cpt/cpt_corpus.jsonl", encoding="utf-8")]
```
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    (OUT / "dataset-metadata.json").write_text(
        json.dumps(
            {
                "title": "Cangjie Training Corpus",
                "id": "cangjie-corpus",
                # Derived from Apache-2.0 (runtime/stdx/compiler) and CC BY 4.0
                # (docs/Corpus) sources, so attribution must be preserved.
                "licenses": [{"name": "CC-BY-4.0"}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"唯一可验证样例 : {len(samples)}")
    print(f"评测集(留出)   : {len(bench)}")
    print(f"SFT 训练       : {len(rest) - n_eval}")
    print(f"SFT 验证       : {n_eval}")
    print(f"CPT 文件       : {kept}  (剔除基准源文件 {dropped_benchfile}，剔除污染副本 {dropped_contaminated})")
    print(f"包大小         : {size_mb:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

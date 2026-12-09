#!/usr/bin/env python3
"""Measure the canonical (deduplicated) Cangjie corpus.

Exact-hash dedup understates overlap: CangjieCorpus repackages cangjie_docs and
cangjie_runtime docs at a different version, so byte-level hashing sees them as
distinct. This script instead selects ONE source per content family and measures
that selection, which is the defensible number to report.

Selection rationale:
  - .cj source: taken from every repo; no family is duplicated across repos.
  - Language guide: cangjie_docs/dev-guide (zh) over CangjieCorpus/manual, because
    it has more chapters (117 vs 105 files).
  - Stdlib API docs: cangjie_runtime/stdlib/doc/libs/std over CangjieCorpus/libs,
    because it covers 41 packages vs 38.
  - stdx API docs: cangjie_stdx/doc/libs_stdx (no competing copy).
  - HarmonyOS API docs: CangjieCorpus/ohos only.
  - waylau-book is EXCLUDED: no LICENSE file, so redistribution is unclear.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "corpus" / "raw"
OUT_DIR = Path(__file__).resolve().parent.parent / "data"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKIP_DIRS = {".git", ".github", ".idea", ".vscode", "node_modules", "__pycache__"}
CJK = re.compile(r"[\u4e00-\u9fff]")
FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)[ \t]*$")
CJ_FENCE_LANGS = {"cangjie", "cj", "cangjie-lang", "cjnative"}

CODE_CHARS_PER_TOKEN = 3.5
CJK_CHARS_PER_TOKEN = 1.0
ASCII_CHARS_PER_TOKEN = 3.5

# (label, repo, path-glob-prefix, kind)
SELECTION = [
    ("stdlib .cj 源码", "cangjie_runtime", "stdlib/", "code"),
    ("stdx .cj 源码", "cangjie_stdx", "src/", "code"),
    ("编译器单测 .cj", "cangjie_compiler", "unittests/", "code"),
    ("cangjie-skills .cj", "cangjie-skills", "", "code"),
    ("语言开发指南(中)", "cangjie_docs", "docs/dev-guide/source_zh_cn/", "doc"),
    ("工具文档(中)", "cangjie_docs", "docs/tools/source_zh_cn/", "doc"),
    ("标准库 API 文档(中)", "cangjie_runtime", "stdlib/doc/libs/std/", "doc"),
    ("stdx API 文档(中)", "cangjie_stdx", "doc/libs_stdx/", "doc"),
    ("鸿蒙 API 文档(中)", "CangjieCorpus", "ohos/zh-cn/", "doc"),
]


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None


def scan_blocks(text: str) -> tuple[int, int]:
    """Return (cangjie_block_count, cangjie_block_chars)."""
    in_block = False
    tagged = False
    blocks = 0
    chars = 0
    cur = 0
    for line in text.splitlines():
        m = FENCE.match(line)
        if m:
            if in_block:
                if tagged:
                    blocks += 1
                    chars += cur
                in_block = False
            else:
                in_block = True
                tagged = (m.group(1) or "").lower() in CJ_FENCE_LANGS
                cur = 0
            continue
        if in_block:
            cur += len(line) + 1
    return blocks, chars


def main() -> int:
    rows = []
    totals = defaultdict(int)

    for label, repo, prefix, kind in SELECTION:
        root = RAW / repo
        if not root.is_dir():
            print(f"skip missing repo {repo}", file=sys.stderr)
            continue
        files = 0
        code_lines = 0
        chars = 0
        cjk = 0
        blocks = 0
        block_chars = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                p = Path(dirpath) / fn
                rel = str(p.relative_to(root)).replace("\\", "/")
                if prefix and not rel.startswith(prefix):
                    continue
                ext = p.suffix.lower()
                if kind == "code" and ext != ".cj":
                    continue
                if kind == "doc" and ext not in {".md", ".markdown"}:
                    continue
                text = read_text(p)
                if text is None or not text.strip():
                    continue
                files += 1
                chars += len(text)
                if kind == "code":
                    code_lines += sum(1 for ln in text.splitlines() if ln.strip())
                else:
                    cjk += len(CJK.findall(text))
                    b, bc = scan_blocks(text)
                    blocks += b
                    block_chars += bc

        if kind == "code":
            tok = int(chars / CODE_CHARS_PER_TOKEN)
            rows.append(
                {
                    "label": label,
                    "repo": repo,
                    "kind": kind,
                    "files": files,
                    "code_lines": code_lines,
                    "tokens_est": tok,
                    "cj_blocks": 0,
                    "block_tokens_est": 0,
                }
            )
        else:
            prose_tok = int(cjk / CJK_CHARS_PER_TOKEN + (chars - cjk) / ASCII_CHARS_PER_TOKEN)
            blk_tok = int(block_chars / CODE_CHARS_PER_TOKEN)
            rows.append(
                {
                    "label": label,
                    "repo": repo,
                    "kind": kind,
                    "files": files,
                    "code_lines": 0,
                    "tokens_est": prose_tok,
                    "cj_blocks": blocks,
                    "block_tokens_est": blk_tok,
                }
            )
            totals["doc_block_tokens"] += blk_tok
            totals["doc_blocks"] += blocks
        totals["tokens"] += rows[-1]["tokens_est"]
        totals["files"] += files
        totals["code_lines"] += code_lines

    out = []
    out.append("# 去重后的可用语料（自动生成）\n")
    out.append(
        "口径：文件数、代码行数、代码块数为**实测**；token 为**折算估计**"
        "（代码 3.5 字符/token，中文 1.0 字符/token，ASCII 文档 3.5 字符/token），"
        "非 tokenizer 实测。\n"
    )
    out.append(
        "选取原则：每个内容族只取一份。CangjieCorpus 的 `manual`/`libs` 与 "
        "cangjie_docs / cangjie_runtime 高度重复（manual 同名文件 99/105 重叠，"
        "libs/std 38 个包 100% 重叠），仅其 `ohos/` 为独有内容，故只取 `ohos/`。\n"
    )
    out.append(
        "**已排除**：`waylau-book`（无 LICENSE 文件）、全部英文版文档（`std_en`/`source_en`，"
        "与中文版语义重复，可按需作为增广单独加入）。\n"
    )
    out.append("## 组成\n")
    out.append("| 内容 | 来源仓库 | 文件数 | 代码行 | 散文估 token | .cj 代码块 | 块内估 token |")
    out.append("|---|---|---|---|---|---|---|")
    for r in rows:
        out.append(
            f"| {r['label']} | {r['repo']} | {r['files']:,} | "
            f"{r['code_lines']:,} | {r['tokens_est']:,} | {r['cj_blocks']:,} | "
            f"{r['block_tokens_est']:,} |"
        )
    out.append(
        f"| **合计** | — | **{totals['files']:,}** | **{totals['code_lines']:,}** | "
        f"**{totals['tokens']:,}** | **{totals['doc_blocks']:,}** | "
        f"**{totals['doc_block_tokens']:,}** |"
    )

    code_tok = sum(r["tokens_est"] for r in rows if r["kind"] == "code")
    doc_tok = sum(r["tokens_est"] for r in rows if r["kind"] == "doc")
    out.append("\n## 汇总口径\n")
    out.append("| 类别 | 估 token |")
    out.append("|---|---|")
    out.append(f"| 独立 .cj 源码 | {code_tok:,} |")
    out.append(f"| 文档散文 | {doc_tok:,} |")
    out.append(f"| 文档内嵌 .cj 代码块 | {totals['doc_block_tokens']:,} |")
    out.append(f"| **总计** | **{code_tok + doc_tok + totals['doc_block_tokens']:,}** |")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "canonical_corpus.md").write_text("\n".join(out), encoding="utf-8")
    (OUT_DIR / "canonical_corpus.json").write_text(
        json.dumps({"rows": rows, "totals": dict(totals)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

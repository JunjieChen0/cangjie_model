#!/usr/bin/env python3
"""Inventory the cloned Cangjie repositories.

Counts real .cj source and documentation per repository, and estimates the
usable training-token budget. Writes a markdown report plus raw JSON.

Counting rules:
  - .git and other VCS metadata are skipped.
  - A line counts as "code" if it has any non-whitespace content.
  - Token figures are ESTIMATES, not measurements: code uses ~3.5 chars/token,
    CJK prose uses ~1.0 char/token (Qwen2.5 tokenizer ballpark).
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
CODE_EXT = {".cj"}
DOC_EXT = {".md", ".markdown"}
OTHER_SRC_EXT = {".cpp", ".cc", ".c", ".h", ".hpp", ".java", ".py", ".rs", ".go", ".js", ".ts"}

CJK = re.compile(r"[\u4e00-\u9fff]")
FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)[ \t]*$")
CJ_FENCE_LANGS = {"cangjie", "cj", "cangjie-lang", "cjnative"}

# Rough chars-per-token ratios. Estimates only.
CODE_CHARS_PER_TOKEN = 3.5
CJK_CHARS_PER_TOKEN = 1.0
ASCII_CHARS_PER_TOKEN = 3.5


def iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            yield Path(dirpath) / fn


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None


def scan_code_blocks(text: str, stats: dict) -> None:
    """Count fenced code blocks in markdown, tracking Cangjie-tagged ones."""
    in_block = False
    tagged_cj = False
    block_lines = 0
    block_chars = 0
    for line in text.splitlines():
        m = FENCE.match(line)
        if m:
            if in_block:
                if tagged_cj:
                    stats["doc_cj_blocks"] += 1
                    stats["doc_cj_block_lines"] += block_lines
                    stats["doc_cj_block_chars"] += block_chars
                in_block = False
            else:
                in_block = True
                lang = (m.group(1) or "").lower()
                tagged_cj = lang in CJ_FENCE_LANGS
                if not lang:
                    stats["doc_untagged_blocks"] += 1
                block_lines = 0
                block_chars = 0
            continue
        if in_block:
            if line.strip():
                block_lines += 1
            block_chars += len(line) + 1


def license_of(repo: Path) -> str:
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING", "LICENCE"):
        p = repo / name
        if p.is_file():
            head = (read_text(p) or "")[:4000]
            if "Apache License" in head and "2.0" in head:
                return "Apache-2.0"
            if "MIT License" in head or "Permission is hereby granted" in head:
                return "MIT"
            if "GNU GENERAL PUBLIC LICENSE" in head.upper():
                m = re.search(r"Version\s+(\d)", head)
                return f"GPL-{m.group(1)}" if m else "GPL"
            if "BSD" in head:
                return "BSD"
            return "other(see LICENSE)"
    return "none-found"


def main() -> int:
    if not RAW.is_dir():
        print(f"missing {RAW}", file=sys.stderr)
        return 1

    repos = sorted(p for p in RAW.iterdir() if p.is_dir())
    report: list[dict] = []

    for repo in repos:
        stats = {
            "repo": repo.name,
            "license": license_of(repo),
            "cj_files": 0,
            "cj_bytes": 0,
            "cj_chars": 0,
            "cj_lines": 0,
            "cj_code_lines": 0,
            "doc_files": 0,
            "doc_bytes": 0,
            "doc_cjk_chars": 0,
            "doc_ascii_chars": 0,
            "doc_cj_blocks": 0,
            "doc_cj_block_lines": 0,
            "doc_cj_block_chars": 0,
            "doc_untagged_blocks": 0,
            "other_src_files": 0,
            "other_src_bytes": 0,
            "cj_top_dirs": defaultdict(lambda: [0, 0]),
            "doc_top_dirs": defaultdict(lambda: [0, 0, 0]),
        }
        for f in iter_files(repo):
            ext = f.suffix.lower()
            try:
                size = f.stat().st_size
            except OSError:
                continue

            if ext in CODE_EXT:
                text = read_text(f)
                if text is None:
                    continue
                lines = text.splitlines()
                stats["cj_files"] += 1
                stats["cj_bytes"] += size
                stats["cj_chars"] += len(text)
                stats["cj_lines"] += len(lines)
                stats["cj_code_lines"] += sum(1 for ln in lines if ln.strip())
                rel = f.relative_to(repo)
                top = rel.parts[0] if len(rel.parts) > 1 else "."
                stats["cj_top_dirs"][top][0] += 1
                stats["cj_top_dirs"][top][1] += sum(1 for ln in lines if ln.strip())
            elif ext in DOC_EXT:
                text = read_text(f)
                if text is None:
                    continue
                stats["doc_files"] += 1
                stats["doc_bytes"] += size
                n_cjk = len(CJK.findall(text))
                stats["doc_cjk_chars"] += n_cjk
                stats["doc_ascii_chars"] += len(text) - n_cjk
                blocks_before = stats["doc_cj_blocks"]
                scan_code_blocks(text, stats)
                rel = f.relative_to(repo)
                top = rel.parts[0] if len(rel.parts) > 1 else "."
                d = stats["doc_top_dirs"][top]
                d[0] += 1
                d[1] += int(n_cjk / CJK_CHARS_PER_TOKEN + (len(text) - n_cjk) / ASCII_CHARS_PER_TOKEN)
                d[2] += stats["doc_cj_blocks"] - blocks_before
            elif ext in OTHER_SRC_EXT:
                stats["other_src_files"] += 1
                stats["other_src_bytes"] += size

        stats["cj_top_dirs"] = dict(
            sorted(stats["cj_top_dirs"].items(), key=lambda kv: -kv[1][1])
        )
        stats["doc_top_dirs"] = dict(
            sorted(stats["doc_top_dirs"].items(), key=lambda kv: -kv[1][1])
        )
        # Estimated tokens (NOT measured).
        stats["cj_tokens_est"] = int(stats["cj_chars"] / CODE_CHARS_PER_TOKEN)
        stats["doc_prose_tokens_est"] = int(
            stats["doc_cjk_chars"] / CJK_CHARS_PER_TOKEN
            + stats["doc_ascii_chars"] / ASCII_CHARS_PER_TOKEN
        )
        stats["doc_cj_block_tokens_est"] = int(
            stats["doc_cj_block_chars"] / CODE_CHARS_PER_TOKEN
        )
        report.append(stats)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "corpus_inventory.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines_out = []
    lines_out.append("# 仓颉语料盘点（自动生成）\n")
    lines_out.append(
        "口径：`.cj` 文件数/行数、文档内代码块数为**实测**；token 数为**折算估计**"
        "（代码按 3.5 字符/token，中文按 1.0 字符/token，ASCII 文档按 3.5 字符/token），"
        "非 tokenizer 实测。\n"
    )
    lines_out.append("## 汇总\n")
    lines_out.append(
        "| 仓库 | 许可 | .cj 文件 | .cj 代码行 | .cj 估 token | 文档文件 | "
        "文档散文估 token | 文档内 .cj 代码块 | 块内估 token |"
    )
    lines_out.append("|---|---|---|---|---|---|---|---|---|")
    tot = defaultdict(int)
    for r in report:
        lines_out.append(
            f"| {r['repo']} | {r['license']} | {r['cj_files']} | "
            f"{r['cj_code_lines']:,} | {r['cj_tokens_est']:,} | {r['doc_files']} | "
            f"{r['doc_prose_tokens_est']:,} | {r['doc_cj_blocks']:,} | "
            f"{r['doc_cj_block_tokens_est']:,} |"
        )
        for k in (
            "cj_files",
            "cj_code_lines",
            "cj_tokens_est",
            "doc_files",
            "doc_prose_tokens_est",
            "doc_cj_blocks",
            "doc_cj_block_tokens_est",
        ):
            tot[k] += r[k]
    lines_out.append(
        f"| **合计** | — | **{tot['cj_files']:,}** | **{tot['cj_code_lines']:,}** | "
        f"**{tot['cj_tokens_est']:,}** | **{tot['doc_files']:,}** | "
        f"**{tot['doc_prose_tokens_est']:,}** | **{tot['doc_cj_blocks']:,}** | "
        f"**{tot['doc_cj_block_tokens_est']:,}** |"
    )

    lines_out.append("\n## 各仓库 .cj 分布（按顶层目录，文件数/代码行）\n")
    for r in report:
        if not r["cj_top_dirs"]:
            lines_out.append(f"### {r['repo']}\n\n无 .cj 文件。\n")
            continue
        lines_out.append(f"### {r['repo']}\n")
        lines_out.append("| 顶层目录 | 文件数 | 代码行 |")
        lines_out.append("|---|---|---|")
        for d, (nf, nl) in list(r["cj_top_dirs"].items())[:15]:
            lines_out.append(f"| `{d}` | {nf} | {nl:,} |")
        lines_out.append("")

    lines_out.append("\n## 各仓库文档分布（按顶层目录）\n")
    for r in report:
        if not r["doc_top_dirs"]:
            continue
        lines_out.append(f"### {r['repo']}\n")
        lines_out.append("| 顶层目录 | 文件数 | 散文估 token | .cj 代码块数 |")
        lines_out.append("|---|---|---|---|")
        for d, (nf, ntok, nblk) in list(r["doc_top_dirs"].items())[:15]:
            lines_out.append(f"| `{d}` | {nf:,} | {ntok:,} | {nblk:,} |")
        lines_out.append("")

    (OUT_DIR / "corpus_inventory.md").write_text("\n".join(lines_out), encoding="utf-8")
    print("\n".join(lines_out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

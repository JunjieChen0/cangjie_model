#!/usr/bin/env python3
"""Cross-repository duplicate analysis for the Cangjie corpus.

Normalizes each .md / .cj file (collapse whitespace, lowercase) and hashes it,
so byte-identical and whitespace-only differences collapse together. Reports
per-repository duplication and a deduplicated token estimate.
"""

from __future__ import annotations

import hashlib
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
TARGET_EXT = {".cj", ".md", ".markdown"}
CJK = re.compile(r"[\u4e00-\u9fff]")
WS = re.compile(r"\s+")

CODE_CHARS_PER_TOKEN = 3.5
CJK_CHARS_PER_TOKEN = 1.0
ASCII_CHARS_PER_TOKEN = 3.5


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None


def norm_hash(text: str) -> str:
    return hashlib.sha256(WS.sub(" ", text).strip().lower().encode("utf-8")).hexdigest()


def token_est(text: str, is_code: bool) -> int:
    if is_code:
        return int(len(text) / CODE_CHARS_PER_TOKEN)
    n_cjk = len(CJK.findall(text))
    return int(n_cjk / CJK_CHARS_PER_TOKEN + (len(text) - n_cjk) / ASCII_CHARS_PER_TOKEN)


def main() -> int:
    records = []  # (repo, relpath, ext, hash, tokens)
    for repo in sorted(p for p in RAW.iterdir() if p.is_dir()):
        for dirpath, dirnames, filenames in os.walk(repo):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() not in TARGET_EXT:
                    continue
                text = read_text(p)
                if text is None or not text.strip():
                    continue
                records.append(
                    (
                        repo.name,
                        str(p.relative_to(repo)).replace("\\", "/"),
                        p.suffix.lower(),
                        norm_hash(text),
                        token_est(text, p.suffix.lower() == ".cj"),
                    )
                )

    by_hash = defaultdict(list)
    for repo, rel, ext, h, tok in records:
        by_hash[h].append((repo, rel, ext, tok))

    dup_groups = {h: v for h, v in by_hash.items() if len(v) > 1}

    per_repo = defaultdict(lambda: {"files": 0, "tokens": 0, "unique_files": 0, "unique_tokens": 0})
    for repo, rel, ext, h, tok in records:
        per_repo[repo]["files"] += 1
        per_repo[repo]["tokens"] += tok
    # First occurrence (sorted by repo, path) is the canonical keeper.
    for h, members in by_hash.items():
        members.sort()
        repo, rel, ext, tok = members[0]
        per_repo[repo]["unique_files"] += 1
        per_repo[repo]["unique_tokens"] += tok

    pair_overlap = defaultdict(int)
    for h, members in dup_groups.items():
        repos = sorted({m[0] for m in members})
        for i in range(len(repos)):
            for j in range(i + 1, len(repos)):
                pair_overlap[(repos[i], repos[j])] += 1

    tot_files = sum(v["files"] for v in per_repo.values())
    tot_tokens = sum(v["tokens"] for v in per_repo.values())
    uniq_files = sum(v["unique_files"] for v in per_repo.values())
    uniq_tokens = sum(v["unique_tokens"] for v in per_repo.values())

    out = []
    out.append("# 跨仓库去重分析（自动生成）\n")
    out.append(
        "口径：文件数与重复组数为**实测**；token 为**折算估计**（代码 3.5 字符/token，"
        "中文 1.0 字符/token，ASCII 文档 3.5 字符/token）。归一化方式：折叠空白 + 转小写后取 SHA256，"
        "因此仅空白/大小写不同的文件会被判为重复；**语义重复（如同一 API 的中英文版本）不会被识别**。\n"
    )
    out.append("## 总量\n")
    out.append("| 指标 | 去重前 | 去重后 | 重复率 |")
    out.append("|---|---|---|---|")
    out.append(
        f"| 文件数 | {tot_files:,} | {uniq_files:,} | "
        f"{100 * (1 - uniq_files / tot_files):.1f}% |"
    )
    out.append(
        f"| 估 token | {tot_tokens:,} | {uniq_tokens:,} | "
        f"{100 * (1 - uniq_tokens / tot_tokens):.1f}% |"
    )

    out.append("\n## 各仓库\n")
    out.append("| 仓库 | 文件数 | 估 token | 去重后文件 | 去重后估 token | 自身重复率 |")
    out.append("|---|---|---|---|---|---|")
    for repo in sorted(per_repo):
        v = per_repo[repo]
        rate = 100 * (1 - v["unique_files"] / v["files"]) if v["files"] else 0.0
        out.append(
            f"| {repo} | {v['files']:,} | {v['tokens']:,} | {v['unique_files']:,} | "
            f"{v['unique_tokens']:,} | {rate:.1f}% |"
        )

    out.append("\n## 跨仓库重复（共享相同内容的文件数）\n")
    if pair_overlap:
        out.append("| 仓库 A | 仓库 B | 重复文件数 |")
        out.append("|---|---|---|")
        for (a, b), n in sorted(pair_overlap.items(), key=lambda kv: -kv[1]):
            out.append(f"| {a} | {b} | {n:,} |")
    else:
        out.append("无跨仓库重复。")

    out.append(f"\n重复组总数：{len(dup_groups):,}\n")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "dedup_report.md").write_text("\n".join(out), encoding="utf-8")
    (OUT_DIR / "dedup_report.json").write_text(
        json.dumps(
            {
                "tot_files": tot_files,
                "uniq_files": uniq_files,
                "tot_tokens_est": tot_tokens,
                "uniq_tokens_est": uniq_tokens,
                "dup_groups": len(dup_groups),
                "per_repo": {k: dict(v) for k, v in per_repo.items()},
                "pair_overlap": {f"{a}|{b}": n for (a, b), n in pair_overlap.items()},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

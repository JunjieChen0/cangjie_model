#!/usr/bin/env python3
"""Locate verifiable Cangjie samples: markdown files carrying a ```cangjie
block plus an expected-output ```text block.

These are the highest-value assets in the corpus: each one is a
(instruction, code, expected_stdout) triple that an execution-based harness can
score without any teacher model.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "corpus" / "raw"
OUT_DIR = Path(__file__).resolve().parent.parent / "data"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SKIP_DIRS = {".git", ".github", ".idea", ".vscode", "node_modules", "__pycache__"}
FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)[ \t]*$")
CJ_LANGS = {"cangjie", "cj", "cangjie-lang", "cjnative"}
OUT_LANGS = {"text", "plaintext", "output", "console"}


def read_text(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        try:
            return p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None


def parse_blocks(text: str):
    """Yield (lang, content) for each fenced block."""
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


def main() -> int:
    hits = []
    stats = {}
    for repo in sorted(p for p in RAW.iterdir() if p.is_dir()):
        n_md = n_cj = n_verifiable = 0
        for p in repo.rglob("*.md"):
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            text = read_text(p)
            if text is None:
                continue
            n_md += 1
            blocks = parse_blocks(text)
            cj = [b for l, b in blocks if l in CJ_LANGS and b.strip()]
            if not cj:
                continue
            n_cj += 1
            outs = [b for l, b in blocks if l in OUT_LANGS and b.strip()]
            if not outs:
                continue
            n_verifiable += 1
            hits.append(
                {
                    "repo": repo.name,
                    "path": str(p.relative_to(repo)).replace("\\", "/"),
                    "title": title_of(text),
                    "n_cj_blocks": len(cj),
                    "n_out_blocks": len(outs),
                    "has_verify_marker": "<!-- verify -->" in text,
                    "code": cj[0],
                    "expected": outs[0],
                }
            )
        stats[repo.name] = {"md": n_md, "with_cj": n_cj, "verifiable": n_verifiable}

    out = []
    out.append("# 可验证样例盘点（自动生成）\n")
    out.append(
        "口径：全部为**实测**。判定标准 = 同一 md 文件内同时存在非空 ```cangjie 代码块"
        "与非空 ```text 输出块。\n"
    )
    out.append("## 各仓库\n")
    out.append("| 仓库 | md 文件 | 含 cangjie 块 | 含期望输出（可验证） |")
    out.append("|---|---|---|---|")
    for repo, s in stats.items():
        out.append(f"| {repo} | {s['md']:,} | {s['with_cj']:,} | {s['verifiable']:,} |")
    tot = {k: sum(s[k] for s in stats.values()) for k in ("md", "with_cj", "verifiable")}
    out.append(
        f"| **合计** | **{tot['md']:,}** | **{tot['with_cj']:,}** | **{tot['verifiable']:,}** |"
    )

    by_dir = {}
    for h in hits:
        key = f"{h['repo']}/{h['path'].rsplit('/', 1)[0]}"
        by_dir[key] = by_dir.get(key, 0) + 1
    out.append("\n## 可验证样例分布（Top 20 目录）\n")
    out.append("| 目录 | 数量 |")
    out.append("|---|---|")
    for k, v in sorted(by_dir.items(), key=lambda kv: -kv[1])[:20]:
        out.append(f"| `{k}` | {v:,} |")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "verifiable_samples.md").write_text("\n".join(out), encoding="utf-8")
    (OUT_DIR / "verifiable_samples.json").write_text(
        json.dumps(hits, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""从仓颉官方 API 文档提取符号级索引，供数据合成时检索上下文。

索引粒度是「符号」而不是「文件」，因为合成时需要针对具体 API 提供精准上下文：
模型的主要错误是不知道哪个类在哪个包、签名长什么样。

输出 JSONL，每行一个符号：
  package   例如 std.collection / stdx.log
  kind      class / interface / struct / enum / func / prop / exception / const
  symbol    符号名
  signature 声明代码块
  doc       功能说明
  example   可运行示例（可能为空）
  expected  示例的期望输出（可能为空）
  source    源文件相对路径
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
KIND = re.compile(
    r"\b(class|interface|struct|enum|func|prop|const|var|exception|type|macro)\b",
    re.IGNORECASE,
)
FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)[ \t]*$")
CJ_LANGS = {"cangjie", "cj", ""}


def parse_blocks(text: str) -> list[tuple[str, str]]:
    """返回 [(lang, content)]，按出现顺序。"""
    out = []
    in_b = False
    lang = ""
    buf: list[str] = []
    for line in text.splitlines():
        m = FENCE.match(line)
        if m:
            if in_b:
                out.append((lang, "\n".join(buf)))
                in_b = False
                buf = []
            else:
                in_b = True
                lang = (m.group(1) or "").lower()
            continue
        if in_b:
            buf.append(line)
    if in_b:
        out.append((lang, "\n".join(buf)))
    return out


def clean_heading(h: str) -> str:
    h = h.replace("\\<", "<").replace("\\>", ">")
    h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h)
    return h.strip()


def package_of(rel: Path) -> str | None:
    """从路径推导包名。"""
    parts = rel.parts
    for i, p in enumerate(parts):
        if p.endswith("_package_api"):
            pkg = parts[i - 1] if i >= 1 else None
            if not pkg:
                return None
            if "libs_stdx" in parts:
                return f"stdx.{pkg}"
            if "libs" in parts and "std" in parts:
                return f"std.{pkg}"
            return None
    return None


def split_symbols(text: str) -> list[tuple[str, str]]:
    """把文件按 ## 标题切成 (heading, body)。"""
    marks = list(HEADING.finditer(text))
    out = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((clean_heading(m.group(1)), text[start:end]))
    return out


def extract_symbol(pkg: str, heading: str, body: str, source: str) -> dict | None:
    km = KIND.search(heading)
    if not km:
        return None
    kind = km.group(1).lower()
    rest = heading[km.end():].strip()
    name = rest.split("<")[0].split("(")[0].strip()
    if not name or not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
        return None

    blocks = parse_blocks(body)
    signature = ""
    for lang, content in blocks:
        if lang in CJ_LANGS and content.strip():
            signature = content.strip()
            break

    doc = ""
    m = re.search(r"功能[：:]\s*(.+?)(?:\n\s*\n|\n#{1,4}\s|$)", body, re.DOTALL)
    if m:
        doc = re.sub(r"\s+", " ", m.group(1)).strip()

    example = ""
    expected = ""
    after_example = body
    em = re.search(r"示例[：:]", body)
    if em:
        after_example = body[em.end():]
        for lang, content in parse_blocks(after_example):
            if lang in CJ_LANGS and "main(" in content and not example:
                example = content.strip()
            elif lang in {"text", "plaintext", "output"} and not expected:
                expected = content.strip()

    if not signature and not doc:
        return None

    return {
        "package": pkg,
        "kind": kind,
        "symbol": name,
        "signature": signature[:1200],
        "doc": doc[:800],
        "example": example[:2000],
        "expected": expected[:800],
        "source": source,
    }


def _richness(row: dict) -> int:
    return (len(row.get("signature", "")) + len(row.get("doc", ""))
            + len(row.get("example", "")) * 2 + len(row.get("expected", "")))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus/raw")
    ap.add_argument("--out", default="data/api_index.jsonl")
    args = ap.parse_args()

    root = Path(args.corpus)
    if not root.is_dir():
        print(f"找不到语料目录 {root}", file=sys.stderr)
        return 1

    # CangjieCorpus 的 libs/ 是 cangjie_runtime 文档的重复副本，而且是截断版
    # （collection_package_class.md 只有 101KB，原始仓库是 396KB），示例大量丢失。
    # 只认 cangjie_runtime 与 cangjie_stdx 这两个原始仓库。
    SKIP_REPOS = {"CangjieCorpus", "cangjie_docs", "cangjie_compiler",
                  "tree-sitter-cangjie", "waylau-book", "cangjie-skills"}

    rows: list[dict] = []
    best: dict[tuple, dict] = {}
    n_files = 0

    for md in root.rglob("*_package_api/*.md"):
        if ".git" in md.parts:
            continue
        rel = md.relative_to(root)
        if rel.parts and rel.parts[0] in SKIP_REPOS:
            continue
        pkg = package_of(rel)
        if not pkg:
            continue
        try:
            text = md.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        n_files += 1
        for heading, body in split_symbols(text):
            row = extract_symbol(pkg, heading, body, str(rel).replace("\\", "/"))
            if not row:
                continue
            key = (row["package"], row["kind"], row["symbol"])
            # 同一符号在多个文件出现时，保留内容最全的那条
            old = best.get(key)
            if old is None or _richness(row) > _richness(old):
                best[key] = row

    rows = sorted(best.values(), key=lambda r: (r["package"], r["kind"], r["symbol"]))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    pkgs = sorted({r["package"] for r in rows})
    kinds = sorted({r["kind"] for r in rows})
    print(f"扫描文件: {n_files}")
    print(f"符号总数: {len(rows)}")
    print(f"包数量  : {len(pkgs)}")
    print(f"符号种类: {', '.join(kinds)}")
    print(f"带示例  : {sum(1 for r in rows if r['example'])}")
    print(f"带期望输出: {sum(1 for r in rows if r['expected'])}")
    print(f"输出 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

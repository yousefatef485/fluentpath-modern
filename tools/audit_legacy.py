#!/usr/bin/env python3
"""Stream-audit legacy FluentPath-data chunks without holding all rows in memory.

Examples:
  python tools/audit_legacy.py --kind sentences --parts 1 2
  python tools/audit_legacy.py --kind vocab --parts 1-10 --out data/manifests/audit-vocab.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.io import fetch_bytes, load_json_gz_bytes  # noqa: E402
from fluentpath_modern.normalize import normalize_arabic, normalize_english  # noqa: E402

BASE = "https://raw.githubusercontent.com/yousefatef485/FluentPath-data/main/"


def parse_parts(spec: str) -> list[int]:
    out: list[int] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        elif chunk:
            out.append(int(chunk))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["vocab", "sentences"], required=True)
    ap.add_argument("--parts", default="1")
    ap.add_argument("--base-url", default=BASE)
    ap.add_argument("--out")
    args = ap.parse_args()

    total = empty = 0
    unique: set[bytes] = set()
    levels = collections.Counter()
    categories = collections.Counter()
    languages = collections.Counter()
    chunks = []
    for part in parse_parts(args.parts):
        if args.kind == "vocab":
            rel = f"data/vocab/vocab_part_{part}.json.gz"
        else:
            rel = f"data/sentences/sentences_part_{part}.json.gz"
        data = fetch_bytes(args.base_url + rel)
        rows = load_json_gz_bytes(data)
        chunks.append({
            "part": part,
            "path": rel,
            "records": len(rows),
            "gzip_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
        for row in rows:
            total += 1
            levels[row.get("level", "")] += 1
            if args.kind == "vocab":
                languages[row.get("lang", "")] += 1
                key = (normalize_english(row.get("word", "")), row.get("lang", ""))
                if not str(row.get("translation") or "").strip():
                    empty += 1
            else:
                categories[row.get("category", "")] += 1
                key = (normalize_english(row.get("en", "")), normalize_arabic(row.get("ar", "")))
                if not str(row.get("en") or "").strip() or not str(row.get("ar") or "").strip():
                    empty += 1
            unique.add(hashlib.blake2b(repr(key).encode(), digest_size=12).digest())
        print(f"{rel}: {len(rows)} rows", file=sys.stderr)

    result = {
        "kind": args.kind,
        "total": total,
        "unique_normalized": len(unique),
        "duplicates": total - len(unique),
        "empty_translation_or_pair": empty,
        "levels": dict(levels),
        "categories": dict(categories),
        "languages": dict(languages),
        "chunks": chunks,
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Extract only legacy sentences labeled Authentic into the new schema.

The remaining legacy sentences are template-generated practice material and are
kept separate; they must not be counted as authentic parallel corpus data.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.io import fetch_bytes, load_json_gz_bytes, write_jsonl_gz  # noqa: E402
from fluentpath_modern.schema import SentenceEntry  # noqa: E402

BASE = "https://raw.githubusercontent.com/yousefatef485/FluentPath-data/main/"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="1")
    ap.add_argument("--out", default="data/processed/legacy-authentic-sentences.jsonl.gz")
    args = ap.parse_args()
    parts = []
    for chunk in args.parts.split(","):
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            parts.extend(range(int(a), int(b) + 1))
        elif chunk.strip():
            parts.append(int(chunk))

    seen = set()
    stats = {"seen": 0, "authentic": 0, "template_or_other": 0, "duplicates": 0}

    def rows():
        for part in parts:
            rel = f"data/sentences/sentences_part_{part}.json.gz"
            for row in load_json_gz_bytes(fetch_bytes(BASE + rel)):
                stats["seen"] += 1
                if row.get("category") != "Authentic":
                    stats["template_or_other"] += 1
                    continue
                entry = SentenceEntry(
                    en=row.get("en", ""), ar=row.get("ar", ""),
                    level="", category="authentic",
                    source="legacy FluentPath-data (provenance unverified; likely Tatoeba-derived)",
                    source_id=str(row.get("id", "")),
                    license="UNVERIFIED - do not redistribute until provenance is confirmed",
                    attribution="Legacy FluentPath-data; original attribution unknown",
                    review_status="provenance_unverified",
                )
                if entry.id in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(entry.id)
                stats["authentic"] += 1
                yield entry.to_dict()

    manifest = write_jsonl_gz(args.out, rows())
    print(json.dumps({**stats, **manifest}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

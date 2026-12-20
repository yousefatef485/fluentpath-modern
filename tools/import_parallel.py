#!/usr/bin/env python3
"""Import EN-AR parallel text (Moses pair files or TSV) into normalized JSONL.gz.

Moses: --en corpus.en --ar corpus.ar
TSV:   --tsv pairs.tsv --en-col 0 --ar-col 1
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.io import write_jsonl_gz  # noqa: E402
from fluentpath_modern.normalize import normalize_arabic, normalize_english, normalize_text  # noqa: E402
from fluentpath_modern.quality import sentence_quality_flags  # noqa: E402
from fluentpath_modern.schema import SentenceEntry  # noqa: E402


def open_text(path: str):
    return gzip.open(path, "rt", encoding="utf-8", errors="replace") if path.endswith(".gz") else open(path, encoding="utf-8", errors="replace")


def iter_pairs(args):
    if args.tsv:
        with open_text(args.tsv) as fh:
            for i, line in enumerate(fh, 1):
                if args.skip_header and i == 1:
                    continue
                cols = line.rstrip("\n").split("\t")
                if len(cols) > max(args.en_col, args.ar_col):
                    yield i, cols[args.en_col], cols[args.ar_col]
    else:
        with open_text(args.en) as en_fh, open_text(args.ar) as ar_fh:
            for i, (en, ar) in enumerate(zip(en_fh, ar_fh), 1):
                yield i, en, ar


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--en")
    ap.add_argument("--ar")
    ap.add_argument("--tsv")
    ap.add_argument("--en-col", type=int, default=0)
    ap.add_argument("--ar-col", type=int, default=1)
    ap.add_argument("--skip-header", action="store_true")
    ap.add_argument("--source", required=True)
    ap.add_argument("--license", required=True)
    ap.add_argument("--attribution", default="")
    ap.add_argument("--category", default="authentic")
    ap.add_argument("--level", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--min-words", type=int, default=2)
    ap.add_argument("--max-chars", type=int, default=500)
    ap.add_argument("--require-terminal-punct", action="store_true",
                    help="keep only EN lines ending in . ! or ? (drops headings/fragments)")
    ap.add_argument("--skip-all-caps", action="store_true")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if not args.tsv and not (args.en and args.ar):
        ap.error("provide --tsv or both --en and --ar")

    seen: set[str] = set()
    stats = {"seen": 0, "kept": 0, "duplicates": 0, "rejected": 0}

    def rows():
        for i, en_raw, ar_raw in iter_pairs(args):
            stats["seen"] += 1
            en, ar = normalize_text(en_raw), normalize_text(ar_raw)
            if len(en.split()) < args.min_words or len(en) > args.max_chars or len(ar) > args.max_chars:
                stats["rejected"] += 1
                continue
            if sentence_quality_flags(en, ar):
                stats["rejected"] += 1
                continue
            if args.require_terminal_punct and not en.endswith((".", "!", "?")):
                stats["rejected"] += 1
                continue
            letters = [c for c in en if c.isalpha()]
            if args.skip_all_caps and letters and all(c.isupper() for c in letters):
                stats["rejected"] += 1
                continue
            key = normalize_english(en) + "\x1f" + normalize_arabic(ar)
            if key in seen:
                stats["duplicates"] += 1
                continue
            seen.add(key)
            entry = SentenceEntry(
                en=en, ar=ar, level=args.level, category=args.category,
                source=args.source, source_id=str(i), license=args.license,
                attribution=args.attribution, review_status="source_imported_unreviewed",
            )
            stats["kept"] += 1
            yield entry.to_dict()
            if args.limit and stats["kept"] >= args.limit:
                return

    manifest = write_jsonl_gz(args.out, rows())
    print(json.dumps({**stats, **manifest}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

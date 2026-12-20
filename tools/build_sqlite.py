#!/usr/bin/env python3
"""Build a local SQLite FTS5 index from processed JSONL.gz shards."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.io import iter_jsonl  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/processed/fluentpath.db")
    ap.add_argument("--shards", nargs="+", required=True)
    args = ap.parse_args()

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE words (
            id TEXT PRIMARY KEY, word TEXT, word_normalized TEXT,
            translation_ar TEXT, level TEXT, part_of_speech TEXT,
            source TEXT, license TEXT, review_status TEXT
        );
        CREATE INDEX idx_words_norm ON words(word_normalized);
        CREATE TABLE sentences (
            id TEXT PRIMARY KEY, en TEXT, ar TEXT, en_normalized TEXT,
            ar_normalized TEXT, category TEXT, source TEXT, license TEXT,
            review_status TEXT
        );
        CREATE INDEX idx_sentences_en ON sentences(en_normalized);
        CREATE VIRTUAL TABLE words_fts USING fts5(word, translation_ar, content='words', content_rowid='rowid');
        CREATE VIRTUAL TABLE sentences_fts USING fts5(en, ar, content='sentences', content_rowid='rowid');
        """
    )
    counts = {"words": 0, "sentences": 0}
    for shard in args.shards:
        for row in iter_jsonl(shard):
            if "word" in row:
                cur = con.execute(
                    "INSERT OR IGNORE INTO words VALUES (?,?,?,?,?,?,?,?,?)",
                    (row["id"], row["word"], row.get("word_normalized", ""),
                     row.get("translation_ar", ""), row.get("level", ""),
                     row.get("part_of_speech", ""), row.get("source", ""),
                     row.get("license", ""), row.get("review_status", "")),
                )
                if cur.rowcount:
                    counts["words"] += 1
                    con.execute(
                        "INSERT INTO words_fts(rowid, word, translation_ar) VALUES (?,?,?)",
                        (cur.lastrowid, row["word"], row.get("translation_ar", "")),
                    )
            elif "en" in row:
                cur = con.execute(
                    "INSERT OR IGNORE INTO sentences VALUES (?,?,?,?,?,?,?,?,?)",
                    (row["id"], row["en"], row["ar"], row.get("en_normalized", ""),
                     row.get("ar_normalized", ""), row.get("category", ""),
                     row.get("source", ""), row.get("license", ""),
                     row.get("review_status", "")),
                )
                if cur.rowcount:
                    counts["sentences"] += 1
                    con.execute(
                        "INSERT INTO sentences_fts(rowid, en, ar) VALUES (?,?,?)",
                        (cur.lastrowid, row["en"], row["ar"]),
                    )
    con.commit()
    con.close()
    print(json.dumps({**counts, "db": str(db_path), "bytes": db_path.stat().st_size}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

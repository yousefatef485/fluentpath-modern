#!/usr/bin/env python3
"""Validate Fluentpath learning v1 outputs; exits nonzero on any failure."""
from __future__ import annotations

import collections
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fluentpath_modern.io import iter_jsonl  # noqa: E402


def main() -> int:
    words = list(iter_jsonl(ROOT / "data/processed/learning-words-v1.jsonl.gz"))
    sentences = list(iter_jsonl(ROOT / "data/processed/learning-sentences-v1.jsonl.gz"))
    decks = json.loads((ROOT / "data/processed/learning-decks-v1.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "data/manifests/learning-v1.json").read_text(encoding="utf-8"))
    errors: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    check(len(words) == manifest["counts"]["words"], "word count differs from manifest")
    check(len(sentences) == manifest["counts"]["sentences"], "sentence count differs from manifest")
    check(len({w["id"] for w in words}) == len(words), "duplicate word IDs")
    check(len({w["lemma"] for w in words}) == len(words), "duplicate lemmas")
    check(len({s["id"] for s in sentences}) == len(sentences), "duplicate sentence IDs")
    check(len({s["en_normalized"] for s in sentences}) == len(sentences), "duplicate English sentences")
    check([w["priority_rank"] for w in words] == list(range(1, len(words) + 1)), "word ranks not contiguous")
    check([s["practice_rank"] for s in sentences] == list(range(1, len(sentences) + 1)), "sentence ranks not contiguous")
    check(all(w["lemma"] and w["translation_ar"] and w["level_estimate"] for w in words), "empty required word field")
    check(all(s["en"] and s["ar"] and s["level_estimate"] for s in sentences), "empty required sentence field")
    check(all(0 <= len(w["examples"]) <= 3 for w in words), "word example count outside 0..3")
    sentence_ids = {s["id"] for s in sentences}
    check(all(eid in sentence_ids for w in words for eid in w["example_sentence_ids"]), "dangling example reference")
    check(all(s["publishable"] is False and s["provenance_status"] == "provenance_unverified" for s in sentences),
          "legacy sentence publishability/provenance flag missing")
    check(all(w["audio"]["cache_key"] and w["srs"]["fsrs_state"]["state"] == "new" for w in words),
          "word audio/SRS fields missing")
    check(all(s["audio"]["cache_key"] and s["srs"]["fsrs_state"]["state"] == "new" for s in sentences),
          "sentence audio/SRS fields missing")
    all_ids = {w["id"] for w in words} | sentence_ids
    for deck in decks["decks"]:
        check(deck["count"] == len(deck["item_ids"]), f"deck count mismatch: {deck['id']}")
        check(len(set(deck["item_ids"])) == len(deck["item_ids"]), f"duplicate deck items: {deck['id']}")
        check(all(item in all_ids for item in deck["item_ids"]), f"dangling deck item: {deck['id']}")

    con = sqlite3.connect(ROOT / "data/processed/fluentpath-learning-v1.db")
    db_counts = {
        table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("words", "sentences", "decks", "deck_items", "word_examples")
    }
    check(db_counts["words"] == len(words), "SQLite word count mismatch")
    check(db_counts["sentences"] == len(sentences), "SQLite sentence count mismatch")
    check(db_counts["decks"] == len(decks["decks"]), "SQLite deck count mismatch")
    check(con.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity_check failed")
    check(con.execute("SELECT COUNT(*) FROM words_fts WHERE words_fts MATCH 'journey OR learn'").fetchone()[0] >= 0,
          "words FTS query failed")
    con.close()

    report = {
        "ok": not errors,
        "errors": errors,
        "words": len(words),
        "sentences": len(sentences),
        "words_with_examples": sum(bool(w["examples"]) for w in words),
        "example_coverage_percent": round(100 * sum(bool(w["examples"]) for w in words) / max(1, len(words)), 2),
        "words_by_level": dict(sorted(collections.Counter(w["level_estimate"] for w in words).items())),
        "sentences_by_level": dict(sorted(collections.Counter(s["level_estimate"] for s in sentences).items())),
        "sqlite_counts": db_counts,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

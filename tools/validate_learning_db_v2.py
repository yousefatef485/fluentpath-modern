#!/usr/bin/env python3
"""Validate learning database v2 outputs and quality gates."""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fluentpath_modern.io import iter_jsonl
from fluentpath_modern.normalize import normalize_english

OUT = ROOT / "data" / "processed"


def main() -> None:
    words = list(iter_jsonl(OUT / "learning-words-v2.jsonl.gz"))
    sentences = list(iter_jsonl(OUT / "learning-sentences-v2.jsonl.gz"))
    q_words = list(iter_jsonl(OUT / "learning-words-quarantine-v2.jsonl.gz"))
    q_sentences = list(iter_jsonl(OUT / "learning-sentences-quarantine-v2.jsonl.gz"))
    legacy = list(iter_jsonl(OUT / "learning-sentences-legacy-unverified-v2.jsonl.gz"))
    decks = json.loads((OUT / "learning-decks-v2.json").read_text(encoding="utf-8"))["decks"]
    manifest = json.loads((ROOT / "data" / "manifests" / "learning-v2.json").read_text(encoding="utf-8"))
    errors: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    check(len({w["id"] for w in words}) == len(words), "duplicate word ids")
    check(len({w["lemma"] for w in words}) == len(words), "duplicate word lemmas")
    check(len({s["id"] for s in sentences}) == len(sentences), "duplicate sentence ids")
    check(len({normalize_english(s["en"]) for s in sentences}) == len(sentences), "duplicate English sentences")
    check([w["priority_rank"] for w in words] == list(range(1, len(words) + 1)), "word ranks not contiguous")
    check([s["priority_rank"] for s in sentences] == list(range(1, len(sentences) + 1)), "sentence ranks not contiguous")
    for word in words:
        check(bool(word["translation_ar"]), f"empty translation: {word['lemma']}")
        check(word["tier"] in {"core", "extended"}, f"bad tier: {word['lemma']}")
        if word["tier"] == "core":
            check(bool(word["examples"]), f"core word without example: {word['lemma']}")
            check(bool(word["pos"]), f"core word without POS: {word['lemma']}")
            check(bool(word["ipa"]) or " " in word["lemma"], f"core word without IPA: {word['lemma']}")
            check(word["gloss_quality_score"] >= 70, f"core gloss below gate: {word['lemma']}")
            check("multiple_senses" not in word["quality"]["issues"], f"core multiple-sense gloss: {word['lemma']}")
    sentence_ids = {s["id"] for s in sentences}
    for word in words:
        check(all(example_id in sentence_ids for example_id in word["example_ids"]),
              f"dangling example refs: {word['lemma']}")
    for sentence in sentences:
        check(bool(sentence["en"] and sentence["ar"]), "empty sentence text")
        check(sentence["publishable"] is True, "main Tatoeba sentence not publishable")
        check("CC BY" in sentence["license"], "sentence license missing")
        if sentence["tier"] == "core":
            check(sentence["word_count"] <= 12, "core sentence too long")
            check(not ({"proper_name_present", "sensitive_or_specialist_content"} & set(sentence["quality"]["issues"])),
                  f"core sentence content flag: {sentence['en']}")
        for clip in sentence["audio"]["human_clips"]:
            check(bool(clip["license"] and clip["url"]), "human audio clip without license/url")
    check(all(w["tier"] == "quarantine" and not w["publishable"] for w in q_words), "quarantine word flags")
    check(all(s["tier"] == "quarantine" for s in q_sentences), "quarantine sentence flags")
    check(all(not s["publishable"] for s in legacy), "legacy sentence publishable")
    all_ids = {w["id"] for w in words} | sentence_ids
    for deck in decks:
        check(deck["count"] == len(deck["item_ids"]), f"deck count mismatch: {deck['id']}")
        check(all(item_id in all_ids for item_id in deck["item_ids"]), f"deck dangling refs: {deck['id']}")
    counts = manifest["counts"]
    check(counts["words_main"] == len(words), "manifest word count")
    check(counts["sentences_main"] == len(sentences), "manifest sentence count")
    check(counts["words_core"] > manifest["benchmark"]["displayed_words_with_pronunciation"],
          "core words do not exceed benchmark")
    conn = sqlite3.connect(OUT / "fluentpath-learning-v2.db")
    check(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "sqlite integrity")
    check(conn.execute("SELECT count(*) FROM words").fetchone()[0] == len(words), "sqlite words")
    check(conn.execute("SELECT count(*) FROM sentences").fetchone()[0] == len(sentences), "sqlite sentences")
    check(conn.execute("SELECT count(*) FROM words_fts WHERE words_fts MATCH 'journey'").fetchone()[0] > 0,
          "words FTS journey")
    check(conn.execute("SELECT count(*) FROM sentences_fts WHERE sentences_fts MATCH 'water'").fetchone()[0] > 0,
          "sentences FTS water")
    conn.close()
    summary = {
        "words": len(words), "core_words": sum(w["tier"] == "core" for w in words),
        "sentences": len(sentences), "core_sentences": sum(s["tier"] == "core" for s in sentences),
        "decks": len(decks), "word_levels": dict(Counter(w["level"] for w in words)),
        "sentence_levels": dict(Counter(s["level"] for s in sentences)),
        "errors": errors,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

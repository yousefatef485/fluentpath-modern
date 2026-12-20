#!/usr/bin/env python3
"""Build Fluentpath learning database v1 from existing local shards.

No downloads.  Core material comes from the short legacy sentence shard
(provenance-unverified, personal-learning/review only) and FreeDict, with a
small explicit curated gloss layer for common words/phrases.  UNPC is not
used for core examples because its formal domain is a poor first teacher.
"""
from __future__ import annotations

import argparse
import csv
import collections
import hashlib
import json
import math
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fluentpath_modern.io import iter_jsonl, write_jsonl_gz  # noqa: E402
from fluentpath_modern.learning import (  # noqa: E402
    CURATED_GLOSSES, LEVEL_METHOD, LOW_PRIORITY, SENTENCE_LEVEL_METHOD,
    TOPIC_KEYWORDS, audio_fields, choose_lemma, infer_pos,
    is_learnable_sentence, sentence_level, srs_fields, stable_learning_id,
    tokens, topics_for_terms, translation_quality_penalty, word_level,
)
from fluentpath_modern.normalize import normalize_arabic, normalize_english  # noqa: E402

DEFAULT_WORD_LIMIT = 2600


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dictionary(path: Path) -> dict[str, dict]:
    out = {}
    for row in iter_jsonl(path):
        key = row.get("word_normalized") or normalize_english(row.get("word", ""))
        if key and row.get("translation_ar"):
            out[key] = row
    return out


CEFR_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}


def load_open_profiles() -> dict:
    """Load small, legally reusable NGSL + CEFR-J/Octanove profile CSVs.

    Raw files stay in git-ignored data/raw/open_profiles.  Derived ranks and
    levels in output records carry source/license/attribution fields; NGSL
    and Octanove adaptations are CC BY-SA 4.0, CEFR-J requires citation.
    """
    base = ROOT / "data/raw/open_profiles"
    ngsl = {}
    ngsl_path = base / "NGSL_12_stats.csv"
    if ngsl_path.exists():
        with ngsl_path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                lemma = normalize_english(row.get("Lemma", ""))
                if lemma:
                    ngsl[lemma] = {
                        "rank": int(float(row["SFI Rank"])),
                        "sfi": float(row["SFI"]),
                        "frequency_per_million": float(row["Adjusted Frequency per Million (U)"]),
                        "source": "New General Service List 1.2 (Browne, Culligan & Phillips)",
                        "license": "CC BY-SA 4.0",
                        "attribution": "Browne, C., Culligan, B. & Phillips, J. (2013). The New General Service List. https://www.newgeneralservicelist.com",
                    }
    cefr: dict[str, list[dict]] = collections.defaultdict(list)
    for filename, source, license_name, attribution in [
        ("cefrj-vocabulary-profile-1.5.csv", "CEFR-J Vocabulary Profile 1.5",
         "Free for research/commercial use with proper citation (Tono Laboratory, TUFS)",
         "The CEFR-J Wordlist Version 1.5. Compiled by Yukio Tono, Tokyo University of Foreign Studies."),
        ("octanove-vocabulary-profile-c1c2-1.0.csv", "Octanove Vocabulary Profile C1/C2 1.0",
         "CC BY-SA 4.0", "Octanove Labs, Octanove Vocabulary Profile C1/C2 1.0."),
    ]:
        path = base / filename
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                headword = normalize_english(row.get("headword", ""))
                # CEFR-J sometimes packs variants such as a.m./A.M./am/AM.
                variants = [normalize_english(v) for v in headword.split("/")]
                for variant in variants:
                    if variant and row.get("CEFR") in CEFR_ORDER:
                        cefr[variant].append({
                            "level": row["CEFR"], "part_of_speech": row.get("pos", ""),
                            "source": source, "license": license_name,
                            "attribution": attribution,
                        })
    return {"ngsl": ngsl, "cefr": dict(cefr)}


def best_cefr(entries: list[dict]) -> dict | None:
    return min(entries, key=lambda e: CEFR_ORDER[e["level"]]) if entries else None


def build_sentences(path: Path, profiles: dict | None = None):
    raw = list(iter_jsonl(path))
    token_frequency = collections.Counter()
    for row in raw:
        token_frequency.update(tokens(row.get("en", "")))

    # One practice card per English sentence.  When several Arabic variants
    # exist (often gender/number variants), keep the shortest readable one
    # and record that alternatives were collapsed.
    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    rejected = collections.Counter()
    for row in raw:
        ok, reasons = is_learnable_sentence(row)
        if not ok:
            rejected.update(reasons)
            continue
        grouped[normalize_english(row["en"])].append(row)

    sentences = []
    for variants in grouped.values():
        row = min(variants, key=lambda r: (len(r["ar"]), len(r["en"]), r.get("source_id", "")))
        toks = tokens(row["en"])
        level, difficulty = sentence_level(row["en"], token_frequency)
        ngsl = (profiles or {}).get("ngsl", {})
        cefr = (profiles or {}).get("cefr", {})
        ngsl_coverage = round(sum(t in ngsl for t in toks) / max(1, len(toks)), 3)
        cefr_levels = [CEFR_ORDER[best_cefr(cefr[t])["level"]] for t in toks if t in cefr and best_cefr(cefr[t])]
        mean_cefr = round(sum(cefr_levels) / len(cefr_levels), 2) if cefr_levels else None
        if mean_cefr is not None:
            difficulty = round(min(100.0, difficulty + max(0.0, mean_cefr - 1.6) * 4), 2)
            level = "A1" if difficulty < 27 else "A2" if difficulty < 39 else "B1" if difficulty < 52 else "B2"
        topics = topics_for_terms(set(toks))
        name_penalty = sum(t in LOW_PRIORITY for t in toks) * 4
        usefulness = round(max(1.0, 100 - difficulty * 0.55 - name_penalty + min(12, len(topics) * 3)), 2)
        sentences.append({
            "id": row["id"],
            "en": row["en"],
            "ar": row["ar"],
            "en_normalized": normalize_english(row["en"]),
            "ar_normalized": normalize_arabic(row["ar"]),
            "en_word_count": len(toks),
            "ar_word_count": len(row["ar"].split()),
            "level_estimate": level,
            "level_method": SENTENCE_LEVEL_METHOD,
            "difficulty_score": difficulty,
            "ngsl_token_coverage": ngsl_coverage,
            "mean_cefr_profile_level": mean_cefr,
            "usefulness_score": usefulness,
            "topics": topics,
            "topic_method": "keyword_lexicon_v1" if topics else "untagged",
            "target_lemmas": [],
            "source": row.get("source", ""),
            "source_id": row.get("source_id", ""),
            "license": row.get("license", ""),
            "attribution": row.get("attribution", ""),
            "provenance_status": "provenance_unverified",
            "review_status": "personal_learning_review_required",
            "publishable": False,
            "arabic_variants_collapsed": len(variants) - 1,
            "audio": audio_fields(row["en"]),
            "srs": srs_fields("sentence"),
        })
    sentences.sort(key=lambda r: (r["difficulty_score"], -r["usefulness_score"], r["en_normalized"]))
    for i, row in enumerate(sentences, 1):
        row["practice_rank"] = i
    return sentences, token_frequency, {
        "source_records": len(raw),
        "kept_unique_english": len(sentences),
        "rejected_reason_counts": dict(sorted(rejected.items())),
    }


def build_words(dictionary: dict[str, dict], sentences: list[dict], limit: int, profiles: dict | None = None):
    lemma_frequency = collections.Counter()
    lemma_documents = collections.Counter()
    lemma_forms: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    sentence_lemmas: dict[str, list[str]] = {}

    pos_context: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for sentence in sentences:
        toks = tokens(sentence["en"])
        lemmas = []
        for i, token in enumerate(toks):
            lemma = choose_lemma(token, dictionary)
            lemmas.append(lemma)
            lemma_frequency[lemma] += 1
            lemma_forms[lemma][token] += 1
            previous = toks[i - 1] if i else ""
            if previous in {"to", "can", "could", "will", "would", "should", "must", "may", "might", "please"}:
                pos_context[lemma]["verb"] += 1
            elif previous in {"the", "a", "an", "my", "your", "his", "her", "our", "their", "this", "that"}:
                pos_context[lemma]["noun"] += 1
            elif previous in {"is", "are", "was", "were", "be", "very", "so", "too", "more", "most"}:
                pos_context[lemma]["adjective"] += 1
        # Curated multi-word phrases get real corpus frequency/examples too.
        joined = " " + " ".join(toks) + " "
        for phrase in CURATED_GLOSSES:
            if " " in phrase and f" {phrase} " in joined:
                lemmas.append(phrase)
                lemma_frequency[phrase] += 1
                lemma_forms[phrase][phrase] += 1
        sentence_lemmas[sentence["id"]] = lemmas
        lemma_documents.update(set(lemmas))

    profiles = profiles or {"ngsl": {}, "cefr": {}}
    ngsl, cefr = profiles.get("ngsl", {}), profiles.get("cefr", {})
    topic_seed = set().union(*TOPIC_KEYWORDS.values()) if TOPIC_KEYWORDS else set()
    candidates = (set(lemma_frequency) | set(CURATED_GLOSSES) |
                  (topic_seed & set(dictionary)) | (set(ngsl) & set(dictionary)) |
                  (set(cefr) & set(dictionary)))
    scored = []
    for lemma in candidates:
        if lemma in LOW_PRIORITY and lemma not in CURATED_GLOSSES:
            continue
        if len(lemma) == 1 and lemma not in CURATED_GLOSSES:
            continue
        curated = CURATED_GLOSSES.get(lemma)
        dictionary_row = dictionary.get(lemma)
        if not curated and not dictionary_row:
            continue
        translation = curated[0] if curated else dictionary_row["translation_ar"]
        frequency = lemma_frequency.get(lemma, 0)
        documents = lemma_documents.get(lemma, 0)
        # Quality over volume: frequency-1 dictionary tail entries are an
        # arbitrary alphabetical slice, so exclude them unless curated or a
        # deliberate topic seed.  This yields a smaller, defensible core.
        if frequency < 2 and not curated and lemma not in topic_seed and lemma not in ngsl:
            continue
        score = 34 * math.log1p(frequency) + 22 * math.log1p(documents)
        if curated:
            score += 42 if " " in lemma else 28
        if lemma in topic_seed:
            score += 10
        if lemma in ngsl:
            score += 58 * (1 - math.log(ngsl[lemma]["rank"] + 1) / math.log(2810))
        cefr_entry = best_cefr(cefr.get(lemma, []))
        if cefr_entry:
            score += {1: 24, 2: 18, 3: 11, 4: 5, 5: 1, 6: 0}[CEFR_ORDER[cefr_entry["level"]]]
        if " " in lemma:
            score += 8
        score -= max(0, len(lemma) - 9) * 1.4
        score -= translation_quality_penalty(translation)
        # A dictionary-only word never seen in an example can still fill a
        # topic deck, but should not outrank words learners will meet.
        if frequency == 0 and not curated:
            score -= 18
        scored.append((score, frequency, documents, lemma))

    scored.sort(key=lambda x: (-x[0], -x[1], x[3]))
    selected = scored[:limit]
    selected_lemmas = {lemma for *_rest, lemma in selected}

    # Link short examples first.  Exact lemma matching only; no invented
    # examples and no formal UNPC examples in the core.
    examples: dict[str, list[dict]] = collections.defaultdict(list)
    for sentence in sentences:
        present = []
        for lemma in sentence_lemmas[sentence["id"]]:
            if lemma in selected_lemmas and lemma not in present:
                present.append(lemma)
        sentence["target_lemmas"] = sorted(
            present,
            key=lambda lemma: -lemma_frequency.get(lemma, 0),
        )[:8]
        for lemma in present:
            if len(examples[lemma]) < 3:
                examples[lemma].append({
                    "sentence_id": sentence["id"],
                    "en": sentence["en"],
                    "ar": sentence["ar"],
                    "level_estimate": sentence["level_estimate"],
                    "topics": sentence["topics"],
                    "source": sentence["source"],
                    "review_status": sentence["review_status"],
                    "publishable": False,
                })

    collocations: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for sentence in sentences:
        lemmas = sentence_lemmas[sentence["id"]]
        for left, right in zip(lemmas, lemmas[1:]):
            if left in selected_lemmas and right in selected_lemmas and left != right:
                collocations[left][f"{left} {right}"] += 1
                collocations[right][f"{left} {right}"] += 1

    words = []
    for rank, (score, frequency, documents, lemma) in enumerate(selected, 1):
        curated = CURATED_GLOSSES.get(lemma)
        dictionary_row = dictionary.get(lemma, {})
        translation = curated[0] if curated else dictionary_row["translation_ar"]
        pos, pos_method = infer_pos(lemma, curated[1] if curated else "")
        cefr_entry = best_cefr(cefr.get(lemma, []))
        if pos == "unknown" and cefr_entry and cefr_entry.get("part_of_speech"):
            pos, pos_method = cefr_entry["part_of_speech"], "cefr_profile_v1"
        if pos == "unknown" and pos_context.get(lemma):
            context_pos, context_count = pos_context[lemma].most_common(1)[0]
            if context_count >= 2:
                pos, pos_method = context_pos, "sentence_context_heuristic_v1"
        heuristic_level, difficulty = word_level(rank, lemma, frequency)
        level = cefr_entry["level"] if cefr_entry else heuristic_level
        level_method = (
            f"{cefr_entry['source']}; lowest listed level for this headword"
            if cefr_entry else LEVEL_METHOD
        )
        forms = [form for form, _ in lemma_forms.get(lemma, collections.Counter()).most_common(12)]
        if lemma not in forms:
            forms.insert(0, lemma)
        topics = topics_for_terms({lemma} | set(forms) | set(lemma.split()))
        topic_method = "keyword_lexicon_v1" if topics else "untagged"
        if not topics:
            example_topics = collections.Counter(
                topic for example in examples.get(lemma, []) for topic in example.get("topics", [])
            )
            inherited = [topic for topic, count in example_topics.items() if count >= 2]
            if inherited:
                topics = sorted(inherited)
                topic_method = "inherited_from_linked_examples_v1"
        words.append({
            "id": stable_learning_id("word", lemma),
            "lemma": lemma,
            "display": lemma,
            "forms": forms,
            "translation_ar": translation,
            "translation_ar_normalized": normalize_arabic(translation),
            "part_of_speech": pos,
            "part_of_speech_method": pos_method,
            "level_estimate": level,
            "heuristic_level_estimate": heuristic_level,
            "level_method": level_method,
            "cefr_profile": cefr_entry,
            "frequency_profile": ngsl.get(lemma),
            "difficulty_score": difficulty,
            "priority_rank": rank,
            "usefulness_score": round(score, 2),
            "corpus_frequency": frequency,
            "document_frequency": documents,
            "frequency_source": "filtered legacy sentence shard (provenance-unverified)",
            "topics": topics,
            "topic_method": topic_method,
            "collocations": [
                {"phrase": phrase, "count": count, "source": "filtered legacy sentence shard; provenance-unverified"}
                for phrase, count in collocations.get(lemma, collections.Counter()).most_common(5)
                if count >= 2
            ],
            "examples": examples.get(lemma, []),
            "example_sentence_ids": [e["sentence_id"] for e in examples.get(lemma, [])],
            "source": "Fluentpath curated gloss v1" if curated else dictionary_row.get("source", ""),
            "dictionary_source": dictionary_row.get("source", ""),
            "license": "Fluentpath-authored; human review pending" if curated else dictionary_row.get("license", ""),
            "review_status": "curated_unreviewed" if curated else "dictionary_unreviewed",
            "publishable": False if curated else None,
            "publishability_note": (
                "Review before publication." if curated else
                "FreeDict shard is GPL-2.0-or-later; keep license-separated and review quality."
            ),
            "audio": audio_fields(lemma),
            "srs": srs_fields("word"),
        })
    return words


def make_decks(words: list[dict], sentences: list[dict]) -> dict:
    decks = []

    def add(deck_id: str, title: str, kind: str, rows: list[dict], description: str):
        decks.append({
            "id": deck_id,
            "title": title,
            "kind": kind,
            "description": description,
            "count": len(rows),
            "item_ids": [r["id"] for r in rows],
            "sample": [
                ({k: r.get(k) for k in ("id", "lemma", "translation_ar", "level_estimate", "topics")}
                 if kind == "words" else
                 {k: r.get(k) for k in ("id", "en", "ar", "level_estimate", "topics")})
                for r in rows[:5]
            ],
        })

    for size in (30, 100, 300, 1000):
        add(f"words-starter-{size}", f"Starter words {size}", "words", words[:size],
            "Highest-priority useful words/phrases first; study in order.")
    for level in ("A1", "A2", "B1", "B2", "C1"):
        add(f"words-{level.lower()}", f"Words {level} (estimated)", "words",
            [w for w in words if w["level_estimate"] == level],
            "Heuristic level band; not a certified CEFR list.")
        add(f"sentences-{level.lower()}", f"Sentences {level} (estimated)", "sentences",
            [s for s in sentences if s["level_estimate"] == level],
            "Short practice sentences sorted easiest first; provenance review required.")
    for topic in sorted(TOPIC_KEYWORDS):
        add(f"words-topic-{topic}", f"Words: {topic.replace('_', ' ')}", "words",
            [w for w in words if topic in w["topics"]], "Keyword-tagged topic deck.")
        add(f"sentences-topic-{topic}", f"Sentences: {topic.replace('_', ' ')}", "sentences",
            [s for s in sentences if topic in s["topics"]], "Keyword-tagged topic deck.")
    return {
        "version": "learning-v1",
        "generated_from": ["freedict-eng-ara.jsonl.gz", "legacy-authentic-sentences.jsonl.gz", "curated gloss layer v1"],
        "notes": [
            "Levels are heuristic estimates, not certified CEFR assignments.",
            "Legacy sentences are provenance-unverified: personal learning/review only, not publishable as-is.",
            "Audio is on demand; cache keys are provided, clips are not pre-generated.",
        ],
        "decks": decks,
    }


def build_sqlite(path: Path, words: list[dict], sentences: list[dict], decks: dict) -> None:
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.executescript("""
        PRAGMA journal_mode=DELETE;
        CREATE TABLE words (
            id TEXT PRIMARY KEY, lemma TEXT NOT NULL, display TEXT, forms_json TEXT,
            translation_ar TEXT NOT NULL, part_of_speech TEXT, level_estimate TEXT,
            difficulty_score REAL, priority_rank INTEGER, usefulness_score REAL,
            corpus_frequency INTEGER, document_frequency INTEGER, topics_json TEXT,
            source TEXT, license TEXT, review_status TEXT, audio_cache_key TEXT,
            audio_text TEXT, record_json TEXT NOT NULL
        );
        CREATE INDEX idx_words_rank ON words(priority_rank);
        CREATE INDEX idx_words_level ON words(level_estimate, priority_rank);
        CREATE TABLE sentences (
            id TEXT PRIMARY KEY, en TEXT NOT NULL, ar TEXT NOT NULL,
            level_estimate TEXT, difficulty_score REAL, usefulness_score REAL,
            practice_rank INTEGER, topics_json TEXT, source TEXT, license TEXT,
            review_status TEXT, publishable INTEGER, audio_cache_key TEXT,
            audio_text TEXT, record_json TEXT NOT NULL
        );
        CREATE INDEX idx_sentences_rank ON sentences(practice_rank);
        CREATE INDEX idx_sentences_level ON sentences(level_estimate, practice_rank);
        CREATE TABLE word_examples (
            word_id TEXT NOT NULL, sentence_id TEXT NOT NULL, position INTEGER NOT NULL,
            PRIMARY KEY (word_id, sentence_id)
        );
        CREATE TABLE decks (
            id TEXT PRIMARY KEY, title TEXT, kind TEXT, description TEXT, item_count INTEGER
        );
        CREATE TABLE deck_items (
            deck_id TEXT NOT NULL, item_id TEXT NOT NULL, position INTEGER NOT NULL,
            PRIMARY KEY (deck_id, item_id)
        );
        CREATE INDEX idx_deck_items_deck ON deck_items(deck_id, position);
        CREATE VIRTUAL TABLE words_fts USING fts5(lemma, translation_ar, content='words', content_rowid='rowid');
        CREATE VIRTUAL TABLE sentences_fts USING fts5(en, ar, content='sentences', content_rowid='rowid');
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    for w in words:
        cur = con.execute(
            "INSERT INTO words VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (w["id"], w["lemma"], w["display"], json.dumps(w["forms"], ensure_ascii=False),
             w["translation_ar"], w["part_of_speech"], w["level_estimate"],
             w["difficulty_score"], w["priority_rank"], w["usefulness_score"],
             w["corpus_frequency"], w["document_frequency"],
             json.dumps(w["topics"]), w["source"], w["license"], w["review_status"],
             w["audio"]["cache_key"], w["audio"]["text"],
             json.dumps(w, ensure_ascii=False, separators=(",", ":"))))
        con.execute("INSERT INTO words_fts(rowid, lemma, translation_ar) VALUES (?,?,?)",
                    (cur.lastrowid, w["lemma"], w["translation_ar"]))
        for pos, sentence_id in enumerate(w["example_sentence_ids"], 1):
            con.execute("INSERT OR IGNORE INTO word_examples VALUES (?,?,?)", (w["id"], sentence_id, pos))
    for s in sentences:
        cur = con.execute(
            "INSERT INTO sentences VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (s["id"], s["en"], s["ar"], s["level_estimate"], s["difficulty_score"],
             s["usefulness_score"], s["practice_rank"], json.dumps(s["topics"]),
             s["source"], s["license"], s["review_status"], int(s["publishable"]),
             s["audio"]["cache_key"], s["audio"]["text"],
             json.dumps(s, ensure_ascii=False, separators=(",", ":"))))
        con.execute("INSERT INTO sentences_fts(rowid, en, ar) VALUES (?,?,?)",
                    (cur.lastrowid, s["en"], s["ar"]))
    for deck in decks["decks"]:
        con.execute("INSERT INTO decks VALUES (?,?,?,?,?)",
                    (deck["id"], deck["title"], deck["kind"], deck["description"], deck["count"]))
        con.executemany("INSERT INTO deck_items VALUES (?,?,?)",
                        [(deck["id"], item_id, i) for i, item_id in enumerate(deck["item_ids"], 1)])
    con.executemany("INSERT INTO metadata VALUES (?,?)", [
        ("version", "learning-v1"),
        ("goal", "practical learning usefulness over raw volume"),
        ("level_method", LEVEL_METHOD),
        ("sentence_level_method", SENTENCE_LEVEL_METHOD),
        ("legacy_sentence_publishable", "false"),
    ])
    con.commit()
    con.execute("VACUUM")
    con.close()


def counter(rows: list[dict], key: str) -> dict:
    return dict(sorted(collections.Counter(str(r.get(key, "")) for r in rows).items()))


def topic_counts(rows: list[dict]) -> dict:
    counts = collections.Counter()
    for row in rows:
        counts.update(row.get("topics", []))
    return dict(sorted(counts.items()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--word-limit", type=int, default=DEFAULT_WORD_LIMIT)
    ap.add_argument("--dictionary", default="data/processed/freedict-eng-ara.jsonl.gz")
    ap.add_argument("--sentences", default="data/processed/legacy-authentic-sentences.jsonl.gz")
    ap.add_argument("--out-dir", default="data/processed")
    args = ap.parse_args()

    dictionary = load_dictionary(ROOT / args.dictionary)
    profiles = load_open_profiles()
    sentences, _freq, sentence_filter = build_sentences(ROOT / args.sentences, profiles)
    words = build_words(dictionary, sentences, args.word_limit, profiles)
    decks = make_decks(words, sentences)

    out = ROOT / args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    words_path = out / "learning-words-v1.jsonl.gz"
    sentences_path = out / "learning-sentences-v1.jsonl.gz"
    decks_path = out / "learning-decks-v1.json"
    db_path = out / "fluentpath-learning-v1.db"
    word_file = write_jsonl_gz(words_path, words)
    sentence_file = write_jsonl_gz(sentences_path, sentences)
    decks_path.write_text(json.dumps(decks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_sqlite(db_path, words, sentences, decks)

    with_examples = sum(bool(w["examples"]) for w in words)
    manifest = {
        "project": "fluentpath-modern",
        "dataset": "learning-v1",
        "goal": "Practical English learning for an Arabic speaker: useful vocabulary, understandable translated examples, levels/topics, on-demand audio and spaced repetition. No fixed million/10M target.",
        "inputs": {
            "dictionary_records": len(dictionary),
            "sentence_filter": sentence_filter,
            "unpc_core_use": "excluded from core examples; formal reference only",
            "ngsl_lemmas_loaded": len(profiles["ngsl"]),
            "cefr_profile_headwords_loaded": len(profiles["cefr"]),
            "words_with_ngsl_rank": sum(bool(w.get("frequency_profile")) for w in words),
            "words_with_cefr_profile": sum(bool(w.get("cefr_profile")) for w in words),
        },
        "counts": {
            "words": len(words),
            "words_with_examples": with_examples,
            "word_example_coverage_percent": round(100 * with_examples / max(1, len(words)), 2),
            "sentences": len(sentences),
            "decks": len(decks["decks"]),
            "deck_items": sum(d["count"] for d in decks["decks"]),
        },
        "words_by_level_estimate": counter(words, "level_estimate"),
        "sentences_by_level_estimate": counter(sentences, "level_estimate"),
        "words_by_topic": topic_counts(words),
        "sentences_by_topic": topic_counts(sentences),
        "words_by_review_status": counter(words, "review_status"),
        "sentences_by_review_status": counter(sentences, "review_status"),
        "files": [
            {"file": f"data/processed/{words_path.name}", **{k: word_file[k] for k in ("records", "raw_bytes", "gzip_bytes", "sha256")}},
            {"file": f"data/processed/{sentences_path.name}", **{k: sentence_file[k] for k in ("records", "raw_bytes", "gzip_bytes", "sha256")}},
            {"file": f"data/processed/{decks_path.name}", "bytes": decks_path.stat().st_size, "sha256": sha256(decks_path)},
            {"file": f"data/processed/{db_path.name}", "bytes": db_path.stat().st_size, "sha256": sha256(db_path)},
        ],
        "limitations": [
            "CEFR labels are heuristic estimates, not certified assignments.",
            "FreeDict translations are dictionary-unreviewed and sometimes archaic or sense-ambiguous.",
            "Legacy sentences are provenance-unverified and marked personal-learning/review only; do not publish as-is.",
            "Topic tags are keyword-based and incomplete; untagged does not mean off-topic.",
            "Audio clips are not pre-generated; records carry on-demand TTS text and cache keys.",
            "UNPC formal sentences are excluded from core learning examples.",
        ],
        "next_best_expansion": "Replace/verify legacy sentence provenance with a licensed learner corpus (e.g. Tatoeba with attribution), then human-review the top 1,000 words and their examples.",
    }
    manifest_path = ROOT / "data/manifests/learning-v1.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

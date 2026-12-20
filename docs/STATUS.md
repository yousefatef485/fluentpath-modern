# Status and audit findings

## Learning database v1 (quality-first)

Built from existing local shards plus small open profile lists; no large
download and no proprietary app/deck content.

- Core words/phrases: **2,600**; with linked examples:
  **2,318 (89.15%)**.
- Word levels: {'A1': 965, 'A2': 840, 'B1': 661, 'B2': 131, 'C1': 3}. Matched headwords use
  CEFR-J Vocabulary Profile 1.5 / Octanove C1-C2 1.0; unmatched items retain
  a labeled heuristic estimate.
- Sentence practice cards: **10,718** unique English
  sentences (1–12 words), levels {'A1': 5424, 'A2': 3920, 'B1': 1165, 'B2': 209}.
  Sentence levels are profile-informed heuristics, not certified CEFR.
- NGSL rank present for 2,034 core words;
  CEFR profile present for 2,391.
- Decks: 42 starter/level/topic decks.
- Every word/sentence has a stable ID, topic tags where defensible,
  on-demand audio text/cache key, and FSRS-compatible SRS state fields.
- Legacy sentences remain provenance-unverified and are marked
  personal-learning/review only (`publishable: false`).

Coverage gaps: 282 core words have no short
local example yet; topic tagging is keyword/example-inherited and incomplete;
FreeDict senses can be archaic or ambiguous; part of speech is unknown for a
small remainder. Next best step: obtain a licensed learner sentence corpus
(Tatoeba with attribution, or verify legacy provenance), then human-review
the top 1,000 words/examples and fill missing examples.


## Legacy FluentPath-data audit (full download audit, parent context)

Vocabulary:

- Total records: 1,000,000
- Unique by `(word, lang)`: 1,000,000
- Empty translations: 999,920 (only 80 non-empty)
- Levels: A1 3,000 · A2 6,000 · B1 21,000 · B2 60,000 · C1 210,000 · C2 700,000
- Later chunks include Arabic words with `lang=ar` and empty translation.
- Conclusion: **not** 1,000,000 English words with Arabic translations.

Sentences:

- Total pairs: 9,000,000
- Unique normalized EN–AR pairs: 9,000,000
- Empty EN or AR: 0
- Gzip size: ~84.6 MB across 90 chunks
- All labeled level B1 (not a credible level assignment)
- Categories:
  - Authentic: 12,573
  - Future Simple: 3,000,000
  - Modals: 2,987,427
  - Prepositional: 2,000,000
  - Continuous: 600,000
  - Time Clause: 200,000
  - Infinitive: 100,000
  - Instrumental: 100,000
- Conclusion: 9M unique translated pairs exist, but ~99.86% are
  template-generated practice sentences, not an authentic parallel corpus.

Audio in the legacy manifest is TTS templates (Youdao/Google endpoints and
Android TTS), not stored clips. Those third-party endpoints must not be baked
into a production product without checking their terms.

## Built locally in this project

- Streaming audit tool (`tools/audit_legacy.py`) with per-chunk SHA-256.
- Normalized schema for words/sentences with source, license, attribution,
  confidence, and review status (`src/fluentpath_modern/schema.py`).
- Legacy authentic extraction: 12,525 unique sentences from chunk 1
  (12,573 labeled Authentic minus 48 duplicates), marked
  `provenance_unverified`.
- FreeDict EN–AR import: 87,424 headwords with Arabic translations,
  GPL-2.0-or-later, license-separated shard
  `data/processed/freedict-eng-ara.jsonl.gz`.
- Parallel-corpus importer for Moses/TSV with dedup and quality filters
  (`tools/import_parallel.py`), ready for UNPC/Tatoeba.
- Audio cache-key/object-path design plus a 5-clip verified TTS sample batch
  (`examples/audio/`).
- UNPC import: downloaded the 2.0 GB OPUS Moses zip (SHA-256
  `504f96e105dbff5b7c221f874cc2175fbc3e66a2d14f625fad36e492286170ff`),
  verified its LICENSE (acknowledge the United Nations; no other
  restrictions), and imported 999,981 filtered, deduplicated EN–AR pairs
  into `data/processed/unpc-en-ar-1m.jsonl.gz`. Domain is formal UN text;
  headings/fragments are filtered but it is not conversational B1 material.
  The full corpus has ~18.5M aligned lines, so scaling this shard to 10M
  authentic pairs is a compute/storage task, not a data-availability task.
- Local SQLite FTS5 index built and query-verified over the FreeDict and
  legacy-authentic shards (87,424 words + 12,525 sentences, ~26 MB db;
  `tools/build_sqlite.py`).

## Blockers

1. **Repository/data hosting**: code/docs/manifests can live in
   `fluentpath-modern`; generated data shards and audio belong in object
   storage or release assets, not ordinary Git history. Old repos were not
   modified.
2. **Vocabulary quality**: prioritize NGSL/CEFR usefulness and reviewed
   Arabic senses over count. Wiktionary/Kaikki and Open English WordNet can
   add POS, senses, forms, IPA, synonyms and collocations in license-separated
   shards; Arabic meanings still need review.
3. **Sentences**: replace or verify the provenance-unverified legacy shard
   with Tatoeba (CC BY 2.0 FR, attribution) or another licensed learner
   corpus. UNPC stays a formal reference, not core examples. Template
   sentences, if ever used, stay separately labeled.
4. **Audio**: prefer exact-text human clips where licensed (Common Voice
   CC0), then licensed on-demand TTS + cache. LibriSpeech (CC BY 4.0) is a
   listening reference, not a word-pronunciation dictionary.
5. **Provenance**: legacy "Authentic" sentences are likely Tatoeba-derived
   (CC BY 2.0 FR) but this is unverified; confirm before redistribution and
   restore attribution.


## Learning database v2 (2026-12-20)

- Quality-gated expansion built locally without overwriting v1/mobile v1.
  Core words 4,230; extended 5,388; quarantined 695. Core sentences 24,167;
  extended 19,527; quarantined 310; legacy unmatched quarantine 8 (the rest of
  the legacy authentic shard matched direct Tatoeba pairs and gained
  provenance/attribution).
- Sources added: NGSL Project NAWL/BSL/TSL/FEL/NDL/SUP, Tatoeba direct EN-AR
  pairs + licensed audio metadata (13,390 sentences / 13,419 clips), Arabic
  WordNet v2 sense-linked glosses, Open English WordNet 2025
  definitions/synonyms/antonyms/word family, CMUdict IPA (9,405 words).
- Common Voice: no clips claimed; bulk metadata distribution moved to Mozilla
  Data Collective on 2025-10-31 and exact-text matching was not verified.
- Manual QA: stratified sample error rates and fixes in `docs/QUALITY_V2.md`.
  Extended tier is not human-reviewed record by record and must be labelled.
- Benchmark: elkhawagaenglish.com displayed +1,250 words with pronunciation on
  2026-12-20; v2 core exceeds it without copying content.

## Learning database v3 (global open sources, 2026-12-20)

- Added without overwriting v1/v2/offline-dict: 6,894 idioms/phrases/
  proverbs/phrasal verbs (Kaikki/Wiktionary CC BY-SA, English gloss+example,
  Arabic only 13), 20,000 formal/academic UNPC sentences (public domain,
  labeled formal tier), 17 Wikibooks grammar lessons (CC BY-SA), 60 Aesop
  graded-reading fables (Gutenberg, public domain), 9,893 WordNet examples
  for 6,841 v2 lemmas (CC BY 4.0). Mobile chunks in
  `data/processed/mobile-v3/` total ~2.24 MB gzip for offline cache.
- Tatoeba EN-AR is exhausted by v2; no proprietary site content was copied.
- Gates, sampled QA error rates, rejections and limitations:
  `docs/QUALITY_V3.md`. Manifest: `data/manifests/learning-v3.json`.
  Rebuild: `python3 tools/build_learning_db_v3.py` (needs Kaikki per-POS
  files in `data/raw/kaikki/`), validate:
  `python3 tools/validate_learning_db_v3.py`.

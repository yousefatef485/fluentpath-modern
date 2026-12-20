# Status and audit findings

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

1. **Repository**: `fluentpath-modern` does not exist yet and the GitHub
   integration cannot create repositories (403). The user must create the
   empty repo and select it for the Muse GitHub App before anything can be
   pushed. Old repos were not modified.
2. **Vocabulary translations**: no legally clean open dataset has 1M distinct
   English words with reliable Arabic translations. FreeDict gives 87,424;
   Wiktionary/Kaikki and Arabic WordNet can add more (share-alike shards).
   Realistic open-dictionary coverage is ~100k–150k headwords. The remainder
   needs machine translation + human review, clearly labeled.
3. **Sentences**: reaching 10M *authentic* pairs requires importing UNPC
   (~18.5M AR–EN aligned lines, formal UN domain) and/or other licensed
   corpora, with heavy filtering. Counting the 9M legacy template sentences
   toward 10M is only honest if they are labeled template-generated practice
   material, separate from authentic data.
4. **Audio**: 10M stored clips are feasible in object storage
   (~0.13 TB at 24 kbps Opus, 4s average) but generation, QA, and CDN egress
   are the real costs. On-demand TTS + cache is recommended; see
   `docs/ARCHITECTURE.md`.
5. **Provenance**: legacy "Authentic" sentences are likely Tatoeba-derived
   (CC BY 2.0 FR) but this is unverified; confirm before redistribution and
   restore attribution.

# Architecture

## Data plane

```text
Sources (UNPC, Tatoeba, FreeDict, Wiktionary, legacy)
  -> ingest (tools/import_*.py, streaming, dedup, quality filters)
  -> license-separated JSONL.gz shards + manifest with SHA-256 per shard
  -> build indexes (SQLite FTS5 for local/dev; Postgres + pg_trgm/FTS in prod)
  -> API (search, word detail, sentence detail, review queues)
  -> web/app clients (lazy loading, pagination, offline packs)
```

Shard rules:

- One source/license per shard; manifest records source, license, attribution,
  record count, raw/gzip bytes, SHA-256, and build command.
- Stable IDs are content hashes of normalized text, so re-imports dedupe
  naturally and audio cache keys survive reordering.
- Every record carries `review_status`; machine/dictionary data is never
  silently promoted to "verified".

## Backend options

- **Dev/local**: SQLite + FTS5, shards on disk. Handles millions of rows for
  search-as-you-type with prefix indexes; ship as offline packs per level.
- **Production**: Postgres (full-text + trigram) behind a small API;
  object storage (S3/R2/GCS) for shards and audio; CDN in front.
- **GitHub** holds code, pipeline, manifests, and small samples — not the
  multi-GB corpora or audio. Release assets or object storage hold data;
  Git LFS only if the repo plan allows the bandwidth.

## Audio: on-demand TTS + cache (recommended)

Do not pre-generate clips for the whole corpus up front. Instead:

1. Client requests audio for a sentence ID.
2. API computes cache key = SHA-256(normalized text, lang, voice, speed, format).
3. Cache hit in object storage -> return CDN URL.
4. Miss -> synthesize with a licensed neural TTS, store Opus clip, return URL.
5. Pre-warm only the most-used sentences (curriculum core, word of the day,
   IELTS packs). Browser/Android TTS remains the offline fallback.

Storage math (payload only, +5% overhead):

| Clips | Avg duration | Bitrate | Storage |
| ---: | ---: | ---: | ---: |
| 10M | 3s | 16 kbps | ~0.063 TB |
| 10M | 4s | 24 kbps | ~0.126 TB |
| 10M | 5s | 32 kbps | ~0.210 TB |
| 20M (EN+AR) | 4s | 24 kbps | ~0.252 TB |

Storage is cheap; synthesis time, QA, and egress dominate. At 10x realtime
synthesis, 10M x 4s clips = ~11,100 single-stream hours (~463 days), so bulk
pre-generation needs a GPU fleet or cloud TTS budget. On-demand caching pays
only for sentences learners actually play, and the cache converges to the
popular subset.

Voice licensing must be checked per model/voice (e.g. Piper voice licenses
vary; some Coqui/XTTS weights are non-commercial). The sample batch in
`examples/audio/` uses ffmpeg/libflite only as a pipeline proof.

## Website integration

The existing Fluentpath artifact keeps its logo, structure, and
no-contact/no-support direction. Integration path:

1. Publish processed shards + manifest to object storage/CDN.
2. Site fetches manifest, lazy-loads shard indexes, and queries the API for
   word/sentence detail and audio URLs.
3. Counters in the UI read from the manifest categories (curated / dictionary
   / machine-translated / authentic / template / audio-cached), never a
   single inflated number.


## Learning database v1 design

The v1 spine follows established, reusable learning-data practice without
copying proprietary app content:

- **Frequency first**: NGSL 1.2 rank/SFI prioritizes words learners meet
  most; local sentence frequency breaks ties toward conversational use.
- **Level profile**: CEFR-J (A1–B2) and Octanove (C1–C2) assign level/POS
  where matched. Sentence difficulty combines length, token rarity, mean
  profile level, NGSL coverage, and clause markers; it remains an estimate.
- **Context before isolation**: each core word links up to three short
  translated examples and up to five attested collocations when available.
- **Retrieval + spacing**: records carry FSRS-compatible state
  (stability, difficulty, reps, lapses, due date, 90% retention target),
  daily new-card caps, interleaved topic decks, and audio shadowing prompts.
- **Audio metadata**: exact-text Common Voice CC0 clips are preferred when
  available; otherwise licensed TTS is synthesized on demand and cached by
  content hash. LibriSpeech is only a long-form listening reference.
- **Provenance in every record**: source, license, attribution, review
  status, and publishability travel with the data, not just the manifest.


## Learning database v2 design

V2 keeps v1 outputs untouched and adds versioned shards. Records are tiered
**core / extended / quarantine** by explicit quality gates (see
`docs/QUALITY_V2.md`): core words need a common Arabic sense, POS, IPA and a
natural linked Tatoeba example; core sentences are direct EN-AR pairs of at
most 12 words without proper-name or sensitive/specialist content flags.
Quarantine and legacy-unverified shards are separate and publishable=false
where provenance is unclear. SQLite FTS5 (`fluentpath-learning-v2.db`) indexes
words and sentences; `learning-mobile-v2.json` is the compact mobile bundle
(main words + core sentences + decks). Human audio is linked only where
Tatoeba metadata gives an explicit reusable license; everything else carries
on-demand TTS cache keys, never a claim that a clip exists.

## Learning database v3 design

V3 adds license-separated collections beside v2 rather than merging into core:
idioms/phrasal verbs (CC BY-SA share-alike), a labeled formal/academic
sentence tier (UNPC public domain), grammar reference (CC BY-SA), public-
domain graded reading, and WordNet example enrichment (CC BY). Compact gzip
chunks in `data/processed/mobile-v3/` (~2.24 MB) are lazy-loaded and added to
the offline cache pack; each record carries source/license/attribution/
review_status. Counters keep core, extended, dictionary, idiom, formal,
grammar and reading categories separate.

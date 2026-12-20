# Fluentpath Modern

Clean local rebuild of Fluentpath's data platform. This project is intentionally
separate from the legacy `FluentPath`, `FluentPath-data`, and `FluentPath-studio`
repositories; nothing here modifies or pushes to them.

## Goal and honest status

Fluentpath is a practical English-learning database for an Arabic speaker.
There is **no fixed million-word or 10-million-sentence target**: useful
vocabulary, understandable translated examples, level/topic organization,
audio, and spaced repetition matter more than raw volume.

### Learning database v1 (built locally)

| Dataset | Count | Notes |
| --- | ---: | --- |
| Core words/phrases | 2,600 | NGSL frequency + CEFR-J/Octanove profile + local example frequency; Arabic meanings from a small curated layer and FreeDict. |
| Words with 1–3 linked examples | 2,318 (89.15%) | Short EN–AR examples; no invented examples. |
| Sentence practice cards | 10,718 | 1–12 words, easiest first, topic/difficulty tags, FSRS-ready state and on-demand audio keys. |
| Study decks | 42 | Starter queues plus level and topic decks for words and sentences. |

Outputs (git-ignored generated data): `learning-words-v1.jsonl.gz`,
`learning-sentences-v1.jsonl.gz`, `learning-decks-v1.json`, and
`fluentpath-learning-v1.db` in `data/processed/`. The tracked manifest is
`data/manifests/learning-v1.json`.

Important honesty limits: CEFR-J/Octanove levels are profile assignments for
matched headwords, while sentence levels and unmatched words are heuristic
estimates. FreeDict meanings are dictionary-unreviewed. Legacy sentences are
provenance-unverified and marked **personal-learning/review only, not
publishable as-is**. UNPC formal sentences are excluded from core examples.


### Learning database v2 (quality-gated expansion)

Overall quality is the priority: **core** records must pass explicit gates
(common Arabic sense, POS, IPA, natural linked example, clear provenance);
uncertain records are quarantined in separate shards, never presented as core.
See `docs/QUALITY_V2.md` for gates, coverage matrix and sampled manual QA.

| Dataset | Count | Notes |
| --- | ---: | --- |
| Core words/phrases | 4,230 | NGSL/CEFR A1-B2 + top academic/business/work spine; all have examples, POS and IPA (or phrase/curated). |
| Extended words | 5,388 | Full NGSL/NAWL/BSL/TSL/FEL/NDL + CEFR A1-C2 spine and frequent Tatoeba lemmas with readable Arabic glosses. |
| Quarantined words | 695 | Missing/ambiguous Arabic sense or inflected form; review queue only. |
| Core sentence cards | 24,167 | Direct Tatoeba EN-AR pairs, <=12 words, no proper-name/sensitive-content flags. |
| Extended sentence cards | 19,527 | Direct Tatoeba pairs up to 20 words or with content flags. |
| Sentences with licensed human audio | 13,390 | Tatoeba clips with explicit reusable license metadata; other audio is on-demand TTS metadata. |
| Study decks | 62 | Starter 30-5000, core/extended, A1-C2, 18 topics, NGSL/NAWL/BSL/TSL/FEL/NDL, phrases/collocations, human-audio sentences. |

Benchmark (2026-12-20): elkhawagaenglish.com displayed **+1,250 words with
pronunciation** (+5,500 questions/exercises, 75 listening dialogues, 50 reading
episodes, +100 grammar rules). Fluentpath v1 already had 2,600 words/phrases;
v2 core alone (4,230) exceeds the displayed benchmark. No benchmark content was
copied or scraped; open sources only.

Outputs are versioned and do not overwrite v1: `learning-words-v2.jsonl.gz`,
`learning-sentences-v2.jsonl.gz`, quarantine/legacy shards,
`learning-decks-v2.json`, `learning-mobile-v2.json`, and
`fluentpath-learning-v2.db` in `data/processed/`; manifests in
`data/manifests/learning-v2.json` and `data/manifests/quality-v2.json`.
Rebuild/validate: `python3 tools/build_learning_db_v2.py && python3 tools/validate_learning_db_v2.py`.

### Source shards behind v1

| Dataset | Verified count | Notes |
| --- | ---: | --- |
| Legacy vocab records | 1,000,000 | 999,920 empty translations; not 1M translated English words. |
| Legacy sentence pairs | 9,000,000 | Only 12,573 labeled Authentic; the rest template-generated. |
| Legacy authentic sentences extracted | 12,525 unique | Provenance unverified; filtered to 10,718 unique practice cards in v1. |
| FreeDict EN–AR headwords | 87,424 | GPL-2.0-or-later, license-separated. |
| NGSL 1.2 lemmas | 2,809 | Frequency spine; CC BY-SA 4.0 with attribution. |
| CEFR-J + Octanove headwords | 8,845 loaded | Level/POS profile; CEFR-J citation required, Octanove CC BY-SA 4.0. |
| UNPC EN–AR sentences | 999,981 | Formal reference only, not core learning examples. |
| Audio sample batch | 5 clips | Pipeline proof; v1 audio is on demand, not pre-generated. |

See `docs/STATUS.md`, `docs/SOURCES.md`, and `docs/ARCHITECTURE.md`.

## Layout

```text
src/fluentpath_modern/   normalization, schema, quality, enrichment, audio cache keys
tools/                   audit / import / extract / audio CLIs
data/raw/                downloaded sources (git-ignored; large)
data/processed/          normalized JSONL.gz shards (license-separated)
data/manifests/          counts, checksums, source metadata
docs/                    status, sources, architecture
examples/audio/          verified TTS sample batch + manifest
tests/                   unit tests
```

## Quick start

```bash
python3 -m unittest discover -s tests -v

# Rebuild + validate learning database v1 (uses local shards and the small
# NGSL/CEFR profile CSVs in data/raw/open_profiles; no large downloads)
python3 tools/build_learning_db.py
python3 tools/validate_learning_db.py

# Audit one legacy chunk (streaming, low memory)
python3 tools/audit_legacy.py --kind sentences --parts 1

# Extract only legacy sentences labeled Authentic
python3 tools/extract_legacy_authentic.py --parts 1

# Parse FreeDict TEI (download first; see docs/SOURCES.md)
python3 tools/import_freedict.py

# Import a Moses parallel corpus (e.g. UNPC ar-en after unzip)
python3 tools/import_parallel.py \
  --en data/raw/unpc/UNPC.en-ar.en --ar data/raw/unpc/UNPC.en-ar.ar \
  --source "United Nations Parallel Corpus v1.0 via OPUS" \
  --license "Public domain with United Nations acknowledgement" \
  --attribution "United Nations" \
  --category authentic --limit 1000000 \
  --out data/processed/unpc-en-ar-1m.jsonl.gz

# Generate the audio sample batch
python3 tools/audio_sample.py
```

### Learning database v3 (global open sources)

Collected only from legally reusable open sources (no proprietary scraping):
6,894 idioms/phrases/proverbs/phrasal verbs (Wiktionary via Kaikki,
CC BY-SA; English gloss + example, Arabic where available), 20,000
formal/academic sentences (UNPC, public domain, labeled formal tier),
17 grammar lessons (Wikibooks, CC BY-SA), 60 Aesop reading fables
(Project Gutenberg, public domain), and 9,893 WordNet examples
(CC BY 4.0). Mobile chunks: `data/processed/mobile-v3/` (~2.24 MB gzip,
offline-cacheable). See `docs/QUALITY_V3.md` for gates, QA and limitations;
manifest `data/manifests/learning-v3.json`.

## Counting rules

Public counters must always distinguish:

- English records indexed vs. distinct English lemmas
- lemmas with open-dictionary Arabic translations vs. machine-translated meanings
- authentic parallel sentences vs. template-generated practice sentences
- profile-assigned CEFR levels vs. heuristic level estimates
- stored audio clips vs. sentences playable via on-demand TTS

Never pad counts with duplicates or template permutations presented as
authentic data.

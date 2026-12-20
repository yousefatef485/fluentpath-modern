# Fluentpath Modern

Clean local rebuild of Fluentpath's data platform. This project is intentionally
separate from the legacy `FluentPath`, `FluentPath-data`, and `FluentPath-studio`
repositories; nothing here modifies or pushes to them.

## Goal and honest status

Target: 1,000,000 English words with Arabic translations, 10,000,000
English sentences translated to Arabic, and audio for sentences.

**This target is not yet met.** Verified so far:

| Dataset | Verified count | Notes |
| --- | ---: | --- |
| Legacy vocab records | 1,000,000 | 999,920 empty translations; later chunks contain Arabic words, so this is not 1M translated English words. |
| Legacy sentence pairs | 9,000,000 | Unique EN–AR pairs, but only 12,573 labeled Authentic; the rest are template-generated practice sentences. All are labeled B1, which is not credible as a level assignment. |
| Legacy authentic sentences extracted | 12,525 unique | Provenance unverified; do not redistribute until confirmed. |
| FreeDict EN–AR headwords | 87,424 | Parsed locally; GPL-2.0-or-later shard, kept license-separated. |
| UNPC EN–AR sentences imported | 999,981 | Filtered/deduped authentic formal UN sentences; public domain with UN acknowledgement. Not conversational learner material. |
| Audio sample batch | 5 clips | Pipeline proof with ffmpeg/libflite; production voice still to be chosen. |

See `docs/STATUS.md` for the full audit and blockers, `docs/SOURCES.md` for
licensing, and `docs/ARCHITECTURE.md` for backend/object-storage design.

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

## Counting rules

Public counters must always distinguish:

- English records indexed vs. distinct English lemmas
- lemmas with open-dictionary Arabic translations vs. machine-translated meanings
- authentic parallel sentences vs. template-generated practice sentences
- stored audio clips vs. sentences playable via on-demand TTS

Never pad counts with duplicates or template permutations presented as
authentic data.

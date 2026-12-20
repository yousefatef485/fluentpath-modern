#!/usr/bin/env python3
"""Build data/manifests/manifest.json from processed shards on disk."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "data" / "manifests" / "manifest.json"

SHARD_META = {
    "freedict-eng-ara.jsonl.gz": {
        "kind": "words",
        "source": "FreeDict eng-ara (Arabeyes.org)",
        "license": "GPL-2.0-or-later",
        "category": "open_dictionary_translated",
    },
    "legacy-authentic-sentences.jsonl.gz": {
        "kind": "sentences",
        "source": "legacy FluentPath-data (provenance unverified)",
        "license": "UNVERIFIED",
        "category": "authentic_unverified_provenance",
    },
    "learning-words-v1.jsonl.gz": {
        "kind": "learning_words",
        "source": "NGSL 1.2 + CEFR-J/Octanove profiles + FreeDict + Fluentpath curated glosses",
        "license": "Mixed: CC BY-SA 4.0 profile adaptations, CEFR-J citation, GPL-2.0-or-later FreeDict; see data/manifests/learning-v1.json",
        "category": "quality_first_core_vocabulary",
    },
    "learning-sentences-v1.jsonl.gz": {
        "kind": "learning_sentences",
        "source": "legacy FluentPath-data (provenance unverified), filtered for learning",
        "license": "UNVERIFIED - personal learning/review only",
        "category": "sentence_practice_provenance_unverified",
    },
    "unpc-en-ar-1m.jsonl.gz": {
        "kind": "sentences",
        "source": "United Nations Parallel Corpus v1.0 via OPUS",
        "license": "Public domain with United Nations acknowledgement",
        "category": "authentic_formal_un",
    },
}


def count_records(path: Path) -> int:
    count = 0
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                count += 1
    return count


def main() -> int:
    shards = []
    for path in sorted(PROCESSED.glob("*.jsonl.gz")):
        meta = SHARD_META.get(path.name, {"kind": "unknown", "source": "", "license": "", "category": "unknown"})
        data = path.read_bytes()
        shards.append({
            "file": f"data/processed/{path.name}",
            **meta,
            "records": count_records(path),
            "gzip_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    manifest = {
        "project": "fluentpath-modern",
        "version": "0.1.0",
        "goal": "Practical learning usefulness over raw volume; no fixed million/10M target.",
        "learning_v1_manifest": "data/manifests/learning-v1.json",
        "legacy_audit": {
            "vocab_records": 1_000_000,
            "vocab_empty_translations": 999_920,
            "sentence_pairs": 9_000_000,
            "sentence_authentic_labeled": 12_573,
            "sentence_template_generated": 8_987_427,
        },
        "shards": shards,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

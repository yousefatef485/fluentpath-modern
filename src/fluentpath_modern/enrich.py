from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

from .normalize import normalize_arabic, normalize_english


def load_dictionary_tsv(path: str | Path) -> dict[str, list[dict]]:
    """Load word<TAB>translation_ar<TAB>pos<TAB>source<TAB>license rows."""
    out: dict[str, list[dict]] = defaultdict(list)
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            word = normalize_english(row.get("word", ""))
            translation = (row.get("translation_ar") or "").strip()
            if word and translation:
                out[word].append(row)
    return dict(out)


def enrich_word(row: dict, dictionary: dict[str, list[dict]]) -> dict:
    if (row.get("translation_ar") or row.get("translation") or "").strip():
        return row
    candidates = dictionary.get(normalize_english(row.get("word", "")), [])
    if not candidates:
        return row
    best = candidates[0]
    row = dict(row)
    row["translation_ar"] = best["translation_ar"].strip()
    row["translation_source"] = best.get("source", "dictionary_tsv")
    row["license"] = row.get("license") or best.get("license", "")
    row["translation_confidence"] = float(best.get("confidence") or 0.8)
    row["review_status"] = "machine_or_dictionary_unreviewed"
    return row


def cooccurrence_candidates(pairs: list[tuple[str, str]], min_count: int = 3) -> dict[str, Counter]:
    """Weak alignment signal from parallel sentences; never treat as verified translation."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for en, ar in pairs:
        en_tokens = {normalize_english(t).strip(".,!?;:\"'()[]") for t in en.split()}
        ar_tokens = {normalize_arabic(t).strip(".,!?;:\"'()[]،؛؟") for t in ar.split()}
        for e in en_tokens:
            if len(e) < 3:
                continue
            for a in ar_tokens:
                if len(a) >= 2:
                    counts[e][a] += 1
    return {k: v for k, v in counts.items() if v and v.most_common(1)[0][1] >= min_count}

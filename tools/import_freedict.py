#!/usr/bin/env python3
"""Parse FreeDict eng-ara TEI into a license-separated dictionary shard."""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.io import write_jsonl_gz  # noqa: E402
from fluentpath_modern.normalize import normalize_english, normalize_text  # noqa: E402
from fluentpath_modern.schema import WordEntry  # noqa: E402

NS = {"tei": "http://www.tei-c.org/ns/1.0"}


def text_of(elem) -> str:
    return normalize_text("".join(elem.itertext())) if elem is not None else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tei", default="data/raw/freedict/eng-ara.tei")
    ap.add_argument("--out", default="data/processed/freedict-eng-ara.jsonl.gz")
    args = ap.parse_args()

    seen = set()
    stats = {"entries": 0, "kept": 0, "duplicates": 0, "missing_translation": 0}

    def rows():
        for _event, entry in ET.iterparse(args.tei, events=("end",)):
            if not entry.tag.endswith("}entry"):
                continue
            stats["entries"] += 1
            orth = entry.find(".//tei:form/tei:orth", NS)
            word = text_of(orth)
            pos = text_of(entry.find(".//tei:gramGrp/tei:pos", NS))
            translations = []
            for cit in entry.findall(".//tei:cit[@type='trans']", NS):
                quote = cit.find(".//tei:quote", NS)
                value = text_of(quote)
                if value:
                    translations.append(value)
            if not translations:
                # Some TEI variants put translations in def elements.
                for definition in entry.findall(".//tei:def", NS):
                    value = text_of(definition)
                    if value:
                        translations.append(value)
            entry.clear()
            if not word or not translations:
                stats["missing_translation"] += 1
                continue
            translation = "؛ ".join(dict.fromkeys(translations))
            key = (normalize_english(word), pos, translation)
            if key in seen:
                stats["duplicates"] += 1
                continue
            seen.add(key)
            stats["kept"] += 1
            yield WordEntry(
                word=word, translation_ar=translation, part_of_speech=pos,
                source="FreeDict eng-ara (Arabeyes.org)",
                license="GPL-2.0-or-later",
                translation_source="FreeDict eng-ara TEI",
                translation_confidence=0.75,
                review_status="dictionary_unreviewed",
            ).to_dict()

    manifest = write_jsonl_gz(args.out, rows())
    print(json.dumps({**stats, **manifest}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

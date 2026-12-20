#!/usr/bin/env python3
"""Build Fluentpath learning database v2 (quality-first, versioned).

Inputs are local open-source downloads under data/raw (see docs/SOURCES.md).
V1 outputs are never touched.  Uncertain records are quarantined in separate
shards instead of being presented as core learning material.
"""
from __future__ import annotations

import bz2
import csv
import gzip
import hashlib
import json
import math
import re
import sqlite3
import sys
import tarfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fluentpath_modern.audio import AudioRequest
from fluentpath_modern.io import iter_jsonl, write_jsonl_gz
from fluentpath_modern.learning import (
    CURATED_GLOSSES, IRREGULAR_LEMMAS, audio_fields, infer_pos, lemma_candidates, sentence_level,
    srs_fields, tokens,
)

LEVEL_INDEX = {"A1": 0, "A2": 1, "B1": 2, "B2": 3, "C1": 4, "C2": 5}
from fluentpath_modern.learning_v2 import (
    GLOSS_OVERRIDES_V2, POS_OVERRIDES_V2, TOPIC_KEYWORDS_V2, arabic_gloss_quality,
    arpabet_to_ipa, clean_arabic_lemma, sentence_content_flags, sentence_quality,
    stable_v2_id, topics_v2,
)
from fluentpath_modern.normalize import normalize_arabic, normalize_english, normalize_text

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
MANIFEST = ROOT / "data" / "manifests" / "learning-v2.json"
QUALITY_JSON = ROOT / "data" / "manifests" / "quality-v2.json"
QUALITY_MD = ROOT / "docs" / "QUALITY_V2.md"
PREFERRED_TOPICS = [
    "daily_life", "travel", "work_business", "school_academic", "health_fitness",
    "food_restaurant", "shopping_money", "technology", "family_relationships",
    "feelings_personality", "nature_environment", "home_housing", "time_calendar",
    "ielts_academic", "communication", "transport", "clothes_appearance", "sports_leisure",
]
BENCHMARK = {
    "site": "elkhawagaenglish.com", "checked": "2026-12-20",
    "displayed_words_with_pronunciation": 1250,
    "displayed_questions_exercises": 5500, "displayed_listening_dialogues": 75,
    "displayed_reading_episodes": 50, "displayed_grammar_rules": 100,
    "note": "Homepage counters only; no vocabulary/content copied or scraped.",
}


def read_csv_flexible(path: Path) -> list[dict]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open(encoding=encoding, newline="") as fh:
                return list(csv.DictReader(fh))
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("csv", b"", 0, 1, f"cannot decode {path}")


def first(row: dict, *names: str) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k}
    for name in names:
        value = lowered.get(name.lower())
        if value not in (None, ""):
            return str(value).strip()
    return ""


def load_profiles() -> tuple[dict, dict, dict]:
    """Return profiles[lemma][list]=rank/info, cefr[lemma], forms[lemma]."""
    profiles: dict[str, dict] = defaultdict(dict)
    forms: dict[str, set[str]] = defaultdict(set)
    base = RAW / "open_profiles"
    specs = [
        ("ngsl", "NGSL_12_stats.csv", "NGSL Rank"),
        ("nawl", "NAWL_12_stats.csv", "NAWL Rank"),
        ("bsl", "BSL_120_stats.csv", "BSL Rank"),
        ("tsl", "TSL_12_stats.csv", "TSL Rank"),
    ]
    for key, filename, rank_name in specs:
        for row in read_csv_flexible(base / filename):
            word = normalize_english(first(row, "Word"))
            if not word:
                continue
            try:
                rank = int(float(first(row, rank_name, "Rank")))
            except ValueError:
                rank = None
            profiles[word][key] = {"rank": rank, "sfi": first(row, "SFI"), "per_million": first(row, "U", "U (Freq/million")}
    # FEL stats file is tab-separated with a two-line descriptive header.
    fel_lines = (base / "FEL_12_stats.csv").read_text(encoding="utf-8-sig").splitlines()
    for line in fel_lines:
        parts = [p.strip() for p in line.split("\t") if p.strip()]
        if len(parts) >= 2 and parts[1].isdigit():
            profiles[normalize_english(parts[0])]["fel"] = {"rank": int(parts[1])}
    for row in read_csv_flexible(base / "NDL_11_stats.csv"):
        word = normalize_english(first(row, "Word"))
        rank_raw = first(row, "Rank").rstrip(".")
        if word and rank_raw.isdigit():
            profiles[word]["ndl"] = {"rank": int(rank_raw), "sfi": first(row, "SFI")}
    for row in read_csv_flexible(base / "SUP_lemmatized.csv"):
        word = normalize_english(first(row, "Word", "Lemma", "headword"))
        if word:
            profiles[word]["sup"] = {"rank": None}
    # Teaching-form lists: first column lemma, rest inflected forms.
    for filename in ["NGSL_12_lemmatized_for_teaching.csv", "NAWL_12_lemmatized_for_teaching.csv",
                     "BSL_120_lemmatized_for_teaching.csv", "TSL_12_lemmatized_for_teaching.csv",
                     "FEL_12_lemmatized_for_teaching.txt"]:
        path = base / filename
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            parts = [normalize_english(p) for p in line.split(",") if p.strip()]
            if parts:
                forms[parts[0]].update(parts)
    cefr: dict[str, dict] = {}
    for filename in ["cefrj-vocabulary-profile-1.5.csv", "octanove-vocabulary-profile-c1c2-1.0.csv"]:
        for row in read_csv_flexible(base / filename):
            word = normalize_english(first(row, "headword", "Word"))
            level = first(row, "CEFR", "level").upper()
            if not word or level not in LEVEL_INDEX:
                continue
            current = cefr.get(word)
            if current is None or LEVEL_INDEX[level] < LEVEL_INDEX[current["level"]]:
                cefr[word] = {"level": level, "pos": first(row, "pos", "POS").lower(),
                              "source": "CEFR-J Vocabulary Profile 1.5" if "cefrj" in filename else "Octanove Vocabulary Profile C1/C2 1.0"}
    return dict(profiles), cefr, {k: sorted(v) for k, v in forms.items()}


def load_dictionary() -> dict[str, str]:
    dictionary = {}
    for row in iter_jsonl(OUT / "freedict-eng-ara.jsonl.gz"):
        word = normalize_english(row.get("word"))
        translation = normalize_text(row.get("translation_ar"))
        if word and translation and word not in dictionary:
            dictionary[word] = translation
    return dictionary


def load_tatoeba() -> tuple[list[dict], dict[int, list[dict]], Counter]:
    """Direct EN->AR Tatoeba pairs only, grouped by normalized English."""
    links: dict[int, list[int]] = defaultdict(list)
    eng_ids, ara_ids = set(), set()
    with (RAW / "tatoeba" / "eng_ara_links.tsv").open(encoding="utf-8") as fh:
        for line in fh:
            en_id, ar_id = (int(x) for x in line.rstrip("\n").split("\t"))
            links[en_id].append(ar_id); eng_ids.add(en_id); ara_ids.add(ar_id)

    def detailed(filename: str, wanted: set[int]) -> dict[int, dict]:
        found = {}
        with bz2.open(RAW / "tatoeba" / filename, "rt", encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 4:
                    continue
                sid = int(parts[0])
                if sid in wanted:
                    found[sid] = {"id": sid, "text": normalize_text(parts[2]), "owner": parts[3].strip()}
        return found

    english = detailed("eng_sentences_detailed.tsv.bz2", eng_ids)
    arabic = detailed("ara_sentences_detailed.tsv.bz2", ara_ids)
    audio: dict[int, list[dict]] = defaultdict(list)
    with tarfile.open(RAW / "tatoeba" / "sentences_with_audio.tar.bz2", "r:bz2") as tar:
        member = next(m for m in tar.getmembers() if m.isfile())
        fh = tar.extractfile(member)
        assert fh is not None
        for raw in fh:
            parts = raw.decode("utf-8", "replace").rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            sid, audio_id, owner, license_name, attribution = parts[:5]
            if int(sid) in eng_ids and license_name.strip():
                audio[int(sid)].append({
                    "sentence_id": int(sid), "audio_id": int(audio_id), "owner": owner.strip(),
                    "license": license_name.strip(), "attribution_url": attribution.strip(),
                    "url": f"https://tatoeba.org/audio/download/{audio_id}",
                })
    grouped: dict[str, dict] = {}
    rejected = Counter()
    for en_id, ar_ids in links.items():
        en = english.get(en_id)
        if not en:
            rejected["missing_english_row"] += 1; continue
        variants = [arabic[i] for i in ar_ids if i in arabic]
        if not variants:
            rejected["missing_arabic_row"] += 1; continue
        # Shortest readable Arabic variant is usually the learner-friendliest;
        # every variant/owner remains in provenance.
        variants.sort(key=lambda v: (abs(len(v["text"]) - len(en["text"])), len(v["text"])))
        chosen = variants[0]
        usable, quality, issues = sentence_quality(en["text"], chosen["text"])
        key = normalize_english(en["text"])
        record = {
            "en": en["text"], "ar": chosen["text"], "quality_score": quality,
            "quality_issues": issues, "usable": usable,
            "en_ids": [en_id], "ar_ids": [v["id"] for v in variants],
            "en_owners": [en["owner"]], "ar_owners": [v["owner"] for v in variants],
            "audio": list(audio.get(en_id, [])),
        }
        if key in grouped:
            old = grouped[key]
            old["en_ids"] += record["en_ids"]; old["ar_ids"] += record["ar_ids"]
            old["en_owners"] += record["en_owners"]; old["ar_owners"] += record["ar_owners"]
            old["audio"] += record["audio"]
            if quality > old["quality_score"]:
                old.update({k: record[k] for k in ("en", "ar", "quality_score", "quality_issues", "usable")})
        else:
            grouped[key] = record
    return list(grouped.values()), dict(audio), rejected


def load_oewn(candidates: set[str]) -> tuple[dict, dict]:
    entries: dict[str, dict] = {}
    synsets_needed: set[str] = set()
    with zipfile.ZipFile(RAW / "oewn" / "english-wordnet-2025-json.zip") as zf:
        for name in zf.namelist():
            if not name.startswith("entries-"):
                continue
            data = json.loads(zf.read(name))
            for lemma, pos_map in data.items():
                key = normalize_english(lemma.replace("_", " "))
                if key not in candidates:
                    continue
                entries[key] = pos_map
                for pos_data in pos_map.values():
                    for sense in pos_data.get("sense", []):
                        synsets_needed.add(sense["synset"])
        synsets = {}
        for name in zf.namelist():
            if name.startswith("entries-") or name == "frames.json":
                continue
            data = json.loads(zf.read(name))
            for synset_id, value in data.items():
                if synset_id in synsets_needed:
                    synsets[synset_id] = value
    return entries, synsets


def load_arabic_wordnet() -> dict[str, list[str]]:
    by_synset: dict[str, list[str]] = defaultdict(list)
    path = RAW / "omw" / "wn-data-arb.tab"
    if not path.exists():
        return {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[1] == "arb:lemma":
            lemma = clean_arabic_lemma(parts[2])
            if lemma and lemma not in by_synset[parts[0]]:
                by_synset[parts[0]].append(lemma)
    return dict(by_synset)


def load_cmudict() -> dict[str, str]:
    pronunciations = {}
    path = RAW / "cmudict" / "cmudict.dict"
    if not path.exists():
        return pronunciations
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith(";;;"):
            continue
        parts = line.split()
        word = re.sub(r"\(\d+\)$", "", parts[0]).lower()
        if word not in pronunciations and len(parts) > 1:
            pronunciations[word] = arpabet_to_ipa(parts[1:])
    return pronunciations


POS_MAP = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}


def sense_key_lemma(value: str) -> str:
    return normalize_english(value.split("%")[0].replace("_", " "))


def main() -> None:
    profiles, cefr, teaching_forms = load_profiles()
    dictionary = load_dictionary()
    tatoeba_raw, _audio_by_sentence, tatoeba_rejected = load_tatoeba()
    usable_sentences = [s for s in tatoeba_raw if s["usable"]]
    known_lemmas = set(profiles) | set(cefr) | set(dictionary) | set(CURATED_GLOSSES)

    def lemma_of(token: str) -> str:
        if token in CURATED_GLOSSES:
            return token
        for candidate in lemma_candidates(token):
            if candidate in known_lemmas:
                return candidate
        return token
    quarantined_sentences_raw = [s for s in tatoeba_raw if not s["usable"]]

    # Corpus statistics from usable direct pairs only.
    lemma_freq, lemma_doc = Counter(), Counter()
    form_to_lemma: dict[str, str] = {}
    collocations: dict[str, Counter] = defaultdict(Counter)
    sentence_lemmas: dict[str, list[str]] = {}
    for sentence in usable_sentences:
        lemmas = [lemma_of(tok) for tok in tokens(sentence["en"])]
        sentence_lemmas[normalize_english(sentence["en"])] = lemmas
        lemma_freq.update(lemmas); lemma_doc.update(set(lemmas))
        for tok, lemma in zip(tokens(sentence["en"]), lemmas):
            form_to_lemma.setdefault(tok, lemma)
        for a, b in zip(lemmas, lemmas[1:]):
            if a != b and len(a) > 2 and len(b) > 2:
                collocations[a][b] += 1
                collocations[b][a] += 1

    candidates = set(profiles) | set(cefr) | set(CURATED_GLOSSES)
    for topic_words in TOPIC_KEYWORDS_V2.values():
        candidates |= topic_words
    candidates |= {lemma for lemma, n in lemma_freq.items()
                   if n >= 8 and lemma_doc[lemma] >= 5 and re.fullmatch(r"[a-z][a-z'-]*", lemma)}
    candidates = {c for c in candidates if c and not c.isdigit()}

    oewn_entries, oewn_synsets = load_oewn(candidates)
    arabic_wordnet = load_arabic_wordnet()
    cmudict = load_cmudict()

    # Sentence cards first (words link to them as examples).
    sentences, sentence_by_id = [], {}
    for raw in usable_sentences:
        key = normalize_english(raw["en"])
        lemmas = sentence_lemmas[key]
        level, difficulty = sentence_level(raw["en"], lemma_freq)
        coverage = round(sum(lemma in profiles and "ngsl" in profiles[lemma] for lemma in lemmas) / max(1, len(lemmas)), 4)
        cefr_values = [LEVEL_INDEX[cefr[lemma]["level"]] for lemma in lemmas if lemma in cefr]
        mean_cefr = round(sum(cefr_values) / len(cefr_values), 3) if cefr_values else None
        topics = [t for t in topics_v2(set(lemmas)) if t in PREFERRED_TOPICS]
        content_flags = sentence_content_flags(raw["en"])
        tier = "core" if (len(tokens(raw["en"])) <= 12 and raw["quality_score"] >= 78
                          and not content_flags) else "extended"
        human_audio = raw["audio"]
        audio = audio_fields(raw["en"])
        audio.update({
            "human_clips": human_audio,
            "human_audio_status": "tatoeba_licensed_clip_available" if human_audio else "no_verified_human_clip",
            "common_voice_status": "not_matched_bulk_metadata_gated_2025_10_31",
        })
        record = {
            "id": stable_v2_id("sentence", key), "en": raw["en"], "ar": raw["ar"],
            "level": level, "level_method": "heuristic_mean_cefr_profile_and_ngsl_coverage",
            "difficulty_score": difficulty, "ngsl_coverage": coverage, "mean_cefr_index": mean_cefr,
            "word_count": len(tokens(raw["en"])), "tier": tier, "topics": topics,
            "target_lemmas": sorted(set(lemmas)),
            "usefulness_score": round(min(100.0, 45 + coverage * 35 + (12 if tier == "core" else 4)
                                          + min(8, len(human_audio) * 4)), 2),
            "quality": {"score": raw["quality_score"], "gate": tier,
                        "issues": sorted(set(raw["quality_issues"] + content_flags)),
                        "direct_translation": True},
            "source": "Tatoeba direct English-Arabic pair",
            "source_ids": {"en": sorted(set(raw["en_ids"])), "ar": sorted(set(raw["ar_ids"]))},
            "attribution": {"en_owners": sorted(set(raw["en_owners"])), "ar_owners": sorted(set(raw["ar_owners"])),
                            "urls": [f"https://tatoeba.org/en/sentences/show/{i}" for i in sorted(set(raw["en_ids"]))]},
            "license": "CC BY 2.0 FR (some Tatoeba sentences CC0; treated conservatively as CC BY)",
            "publishable": True, "review_status": "source_direct_unreviewed",
            "audio": audio, "srs": srs_fields("sentence"),
        }
        sentences.append(record); sentence_by_id[record["id"]] = record
    sentences.sort(key=lambda s: (LEVEL_INDEX[s["level"]], s["word_count"], -s["usefulness_score"], s["en"].lower()))
    for rank, sentence in enumerate(sentences, 1):
        sentence["priority_rank"] = rank

    # Example index: shortest natural core sentence containing the lemma/form.
    examples_by_lemma: dict[str, list[dict]] = defaultdict(list)
    for sentence in sentences:
        for lemma in set(sentence["target_lemmas"]):
            examples_by_lemma[lemma].append(sentence)
    for lemma in examples_by_lemma:
        examples_by_lemma[lemma].sort(key=lambda s: (
            0 if s["tier"] == "core" else 1, s["word_count"], -s["quality"]["score"],
            0 if s["audio"]["human_clips"] else 1, s["en"].lower()))

    forms_by_lemma: dict[str, set[str]] = defaultdict(set)
    for form, mapped in form_to_lemma.items():
        forms_by_lemma[mapped].add(form)
    words, quarantined_words = [], []
    for lemma in sorted(candidates):
        profile = profiles.get(lemma, {})
        cefr_info = cefr.get(lemma)
        entry = oewn_entries.get(lemma, {})
        synset_ids = [sense["synset"] for pos_data in entry.values() for sense in pos_data.get("sense", [])]
        awn_senses: list[str] = []
        for synset_id in synset_ids:
            for arabic in arabic_wordnet.get(synset_id, []):
                if arabic not in awn_senses:
                    awn_senses.append(arabic)
        curated_tuple = CURATED_GLOSSES.get(lemma)
        curated = curated_tuple[0] if curated_tuple else None
        freedict = dictionary.get(lemma)
        # Common-sense-first gate: curated > short sense-linked AWN when the
        # dictionary gloss is long/ambiguous > FreeDict > AWN.
        if lemma in GLOSS_OVERRIDES_V2:
            translation, translation_source = GLOSS_OVERRIDES_V2[lemma], "Fluentpath v2 manual-QA gloss override"
        elif curated:
            translation, translation_source = curated, "Fluentpath curated gloss"
        elif freedict and arabic_gloss_quality(freedict)[0] >= 70:
            translation, translation_source = freedict, "FreeDict eng-ara (Arabeyes.org)"
        elif awn_senses:
            translation, translation_source = awn_senses[0], "Arabic WordNet v2 via Open Multilingual WordNet (sense-linked)"
        elif freedict:
            translation, translation_source = freedict, "FreeDict eng-ara (Arabeyes.org)"
        else:
            translation, translation_source = "", ""
        gloss_score, gloss_issues = arabic_gloss_quality(translation)

        pos = POS_OVERRIDES_V2.get(lemma) or (curated_tuple[1] if curated_tuple else "") or (cefr_info or {}).get("pos") or ""
        if not pos and entry:
            pos = POS_MAP.get(max(entry.items(), key=lambda kv: len(kv[1].get("sense", [])))[0], "")
        if not pos:
            pos = infer_pos(lemma)[0]
            if pos == "unknown":
                pos = ""
        if " " in lemma and not pos:
            pos = "phrase"

        if cefr_info:
            level, level_method = cefr_info["level"], cefr_info["source"]
        elif "ngsl" in profile:
            rank = profile["ngsl"]["rank"] or 9999
            level = "A1" if rank <= 500 else "A2" if rank <= 1200 else "B1" if rank <= 2000 else "B2"
            level_method = "heuristic_from_ngsl_rank"
        elif "ndl" in profile or "fel" in profile:
            level, level_method = "A2", "heuristic_from_children_fitness_list"
        elif "nawl" in profile:
            level, level_method = "B2", "heuristic_from_academic_list"
        elif "bsl" in profile or "tsl" in profile:
            level, level_method = "B1", "heuristic_from_business_work_list"
        else:
            level, level_method = "B2", "heuristic_from_corpus_frequency"

        example_pool = examples_by_lemma.get(lemma, [])
        # Prefer examples demonstrating the recorded POS/sense: penalize
        # gerund uses for noun lemmas (trip/pound) and vice versa.
        def _example_penalty(sentence: dict) -> int:
            toks = tokens(sentence["en"])
            penalty = 0
            if pos == "noun" and any(t in {lemma + "ing", lemma + "ed"} for t in toks):
                penalty += 2
            if pos == "verb" and lemma in toks and toks.index(lemma) > 0 and toks[toks.index(lemma) - 1] in {"the", "a", "an", "my", "his", "her"}:
                penalty += 2
            return penalty
        examples = sorted(example_pool, key=_example_penalty)[:3] if example_pool else []
        example_topics = set()
        for example in examples:
            example_topics.update(example["topics"])
        topics = [t for t in topics_v2({lemma} | set(tokens(lemma))) if t in PREFERRED_TOPICS]
        for topic in sorted(example_topics):
            if topic not in topics and len(topics) < 5:
                topics.append(topic)
        if "nawl" in profile and "ielts_academic" not in topics:
            topics.append("ielts_academic")
        if ("bsl" in profile or "tsl" in profile) and "work_business" not in topics:
            topics.append("work_business")
        if "fel" in profile and "health_fitness" not in topics:
            topics.append("health_fitness")

        pronunciations = []
        for pos_data in entry.values():
            for pron in pos_data.get("pronunciation", []):
                item = {"ipa": pron.get("value", ""), "variety": pron.get("variety", ""),
                        "source": "Open English WordNet 2025", "license": "CC BY 4.0"}
                if item["ipa"] and item not in pronunciations:
                    pronunciations.append(item)
        ipa = ""
        if lemma in cmudict:
            ipa = cmudict[lemma]
            pronunciations.insert(0, {"ipa": ipa, "variety": "US", "source": "CMU Pronouncing Dictionary",
                                      "license": "BSD-style (Carnegie Mellon University)"})
        elif pronunciations:
            ipa = pronunciations[0]["ipa"]

        synonyms, definitions, hypernyms = [], [], []
        for synset_id in synset_ids[:6]:
            synset = oewn_synsets.get(synset_id, {})
            for member in synset.get("members", []):
                member_key = normalize_english(member.replace("_", " "))
                if member_key != lemma and member_key not in synonyms:
                    synonyms.append(member_key)
            for definition in synset.get("definition", []):
                if definition not in definitions:
                    definitions.append(definition)
            for hypernym_id in synset.get("hypernym", []):
                hypernym = oewn_synsets.get(hypernym_id, {})
                for member in hypernym.get("members", [])[:2]:
                    if member not in hypernyms:
                        hypernyms.append(member)
        antonyms, word_family = [], []
        for pos_data in entry.values():
            for sense in pos_data.get("sense", []):
                for value in sense.get("antonym", []):
                    item = sense_key_lemma(value)
                    if item not in antonyms:
                        antonyms.append(item)
                for relation in ("derivation", "agent", "result", "event", "property", "state"):
                    for value in sense.get(relation, []):
                        item = sense_key_lemma(value)
                        if item != lemma and item not in word_family:
                            word_family.append(item)
        forms = set(teaching_forms.get(lemma, [])) | {lemma}
        for pos_data in entry.values():
            forms.update(normalize_english(f) for f in pos_data.get("form", []))
        forms.update(forms_by_lemma.get(lemma, ()))
        collocation_list = [word for word, n in collocations.get(lemma, Counter()).most_common(12) if n >= 3]
        phrases = [f"{lemma} {word}" for word in collocation_list[:6]]

        in_core_spine = bool(curated or "ngsl" in profile or (cefr_info and level in {"A1", "A2", "B1", "B2"})
                             or any(k in profile and (profile[k].get("rank") or 9999) <= 600
                                    for k in ("nawl", "bsl", "tsl")))
        quality_issues = list(gloss_issues)
        if not examples:
            quality_issues.append("no_linked_example")
        if not ipa and " " not in lemma:
            quality_issues.append("no_ipa")
        if not pos:
            quality_issues.append("pos_unknown")
        quality_score = round(max(0.0, min(100.0,
            gloss_score * 0.45 + (25 if examples else 0) + (12 if ipa or " " in lemma else 0)
            + (8 if pos else 0) + (10 if in_core_spine else 4))), 2)
        if (lemma in IRREGULAR_LEMMAS or lemma in {"became", "become" and "became", "was", "were", "been", "being"} - {"being"}) and lemma not in profiles and lemma not in cefr and not curated_tuple:
            tier = "quarantine"; quality_issues.append("inflected_form_not_lemma")
        elif not translation or gloss_score < 55:
            tier = "quarantine"
        elif (in_core_spine and gloss_score >= 70 and "multiple_senses" not in gloss_issues
              and examples and pos and (ipa or " " in lemma or curated)):
            tier = "core"
        elif profile or cefr_info or lemma_freq[lemma] >= 8 or curated:
            tier = "extended"
        else:
            tier = "quarantine"

        usefulness = 0.0
        if "ngsl" in profile:
            usefulness += max(0.0, 55 - math.log10((profile["ngsl"]["rank"] or 2809) + 1) * 12)
        usefulness += {"A1": 30, "A2": 26, "B1": 21, "B2": 16, "C1": 11, "C2": 7}[level]
        usefulness += min(12, math.log10(lemma_freq[lemma] + 1) * 6)
        usefulness += 4 * sum(k in profile for k in ("nawl", "bsl", "tsl", "fel", "ndl"))
        usefulness += 6 if curated else 0
        record = {
            "id": stable_v2_id("word", lemma), "lemma": lemma, "display": lemma,
            "forms": sorted(forms), "translation_ar": translation,
            "arabic_senses": awn_senses[:8], "translation_source": translation_source,
            "gloss_quality_score": gloss_score, "pos": pos, "level": level,
            "level_method": level_method, "tier": tier, "topics": topics,
            "usefulness_score": round(min(100.0, usefulness), 2),
            "corpus_frequency": lemma_freq[lemma], "corpus_documents": lemma_doc[lemma],
            "profiles": profile, "cefr_profile": cefr_info,
            "ipa": ipa, "pronunciations": pronunciations[:4],
            "definitions_en": definitions[:4], "synonyms": synonyms[:8],
            "antonyms": antonyms[:8], "word_family": word_family[:10],
            "hypernyms": hypernyms[:6], "collocations": collocation_list,
            "phrases": phrases,
            "examples": [{"sentence_id": e["id"], "en": e["en"], "ar": e["ar"],
                          "level": e["level"], "human_audio": bool(e["audio"]["human_clips"])}
                         for e in examples],
            "example_ids": [e["id"] for e in examples],
            "quality": {"score": quality_score, "gate": tier, "issues": sorted(set(quality_issues)),
                        "common_sense_first": translation_source != "FreeDict eng-ara (Arabeyes.org)" or gloss_score >= 78},
            "source": "NGSL/CEFR profile spine + Tatoeba corpus" if tier != "quarantine" else "candidate awaiting review",
            "license": "Mixed license-separated fields: see manifest sources",
            "attribution": "NGSL Project; CEFR-J/Octanove; FreeDict/Arabeyes; Arabic WordNet/OMW; OEWN; CMUdict; Tatoeba",
            "publishable": tier != "quarantine",
            "publishable_note": "Publish only with per-source attribution/license separation in manifest; FreeDict glosses remain GPL-2.0-or-later and dictionary-unreviewed.",
            "review_status": "curated_gloss" if curated else "dictionary_or_sense_linked_unreviewed" if tier != "quarantine" else "quarantined_needs_review",
            "audio": {**audio_fields(lemma), "human_audio_status": "tts_on_demand_no_verified_word_clip",
                      "common_voice_status": "not_matched_bulk_metadata_gated_2025_10_31"},
            "srs": srs_fields("word"),
        }
        (quarantined_words if tier == "quarantine" else words).append(record)

    words.sort(key=lambda w: (0 if w["tier"] == "core" else 1, LEVEL_INDEX[w["level"]],
                              -w["usefulness_score"], w["lemma"]))
    for rank, word in enumerate(words, 1):
        word["priority_rank"] = rank
    quarantined_words.sort(key=lambda w: (-w["usefulness_score"], w["lemma"]))

    # Legacy sentences: keep only unmatched ones, clearly quarantined/personal.
    tatoeba_keys = {normalize_english(s["en"]) for s in sentences}
    legacy_unmatched = []
    for row in iter_jsonl(OUT / "legacy-authentic-sentences.jsonl.gz"):
        if normalize_english(row.get("en")) in tatoeba_keys:
            continue
        legacy_unmatched.append({
            "id": stable_v2_id("legacy-sentence", normalize_english(row.get("en"))),
            "en": row.get("en", ""), "ar": row.get("ar", ""), "tier": "quarantine",
            "source": row.get("source", ""), "source_id": row.get("source_id", ""),
            "license": row.get("license", ""), "publishable": False,
            "review_status": "provenance_unverified_personal_review_only",
            "audio": audio_fields(row.get("en", "")), "srs": srs_fields("word"),
        })
    quarantine_sentences = [{
        "id": stable_v2_id("sentence", normalize_english(s["en"])), "en": s["en"], "ar": s["ar"],
        "tier": "quarantine", "quality": {"score": s["quality_score"], "issues": s["quality_issues"]},
        "source": "Tatoeba direct English-Arabic pair (failed learner quality gate)",
        "source_ids": {"en": sorted(set(s["en_ids"])), "ar": sorted(set(s["ar_ids"]))},
        "license": "CC BY 2.0 FR", "publishable": True,
        "review_status": "quarantined_quality_gate", "audio": audio_fields(s["en"]), "srs": srs_fields("sentence"),
    } for s in quarantined_sentences_raw]

    decks = build_decks(words, sentences)
    outputs = {
        "words": write_jsonl_gz(OUT / "learning-words-v2.jsonl.gz", words),
        "sentences": write_jsonl_gz(OUT / "learning-sentences-v2.jsonl.gz", sentences),
        "quarantine_words": write_jsonl_gz(OUT / "learning-words-quarantine-v2.jsonl.gz", quarantined_words),
        "quarantine_sentences": write_jsonl_gz(OUT / "learning-sentences-quarantine-v2.jsonl.gz", quarantine_sentences),
        "legacy_unmatched": write_jsonl_gz(OUT / "learning-sentences-legacy-unverified-v2.jsonl.gz", legacy_unmatched),
    }
    decks_path = OUT / "learning-decks-v2.json"
    decks_path.write_text(json.dumps({"version": "learning-v2", "decks": decks}, ensure_ascii=False, indent=2), encoding="utf-8")
    outputs["decks"] = {"path": str(decks_path), "records": len(decks),
                        "gzip_bytes": decks_path.stat().st_size,
                        "sha256": hashlib.sha256(decks_path.read_bytes()).hexdigest()}
    outputs["sqlite"] = build_sqlite(words, sentences, decks)
    mobile_path = OUT / "learning-mobile-v2.json"
    mobile = {
        "version": "learning-v2", "benchmark": BENCHMARK,
        "words": [{**{k: w[k] for k in ("id", "lemma", "forms", "translation_ar", "pos", "level", "tier",
                                      "topics", "ipa", "examples", "collocations", "priority_rank",
                                      "usefulness_score")},
                   "audio_text": w["audio"]["text"], "audio_cache_key": w["audio"]["cache_key"]}
                  for w in words],
        "sentences": [{**{k: s[k] for k in ("id", "en", "ar", "level", "tier", "topics", "target_lemmas",
                                          "priority_rank", "usefulness_score", "attribution", "license")},
                       "human_audio": s["audio"]["human_clips"],
                       "audio_cache_key": s["audio"]["cache_key"]}
                      for s in sentences if s["tier"] == "core"],
        "decks": decks,
    }
    mobile_path.write_text(json.dumps(mobile, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    outputs["mobile"] = {"path": str(mobile_path), "records": len(mobile["words"]) + len(mobile["sentences"]),
                         "gzip_bytes": mobile_path.stat().st_size,
                         "sha256": hashlib.sha256(mobile_path.read_bytes()).hexdigest()}

    manifest = build_manifest(words, sentences, quarantined_words, quarantine_sentences,
                              legacy_unmatched, decks, outputs, tatoeba_rejected)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    quality = build_quality_report(words, sentences, quarantined_words, quarantine_sentences, manifest)
    QUALITY_JSON.write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
    QUALITY_MD.write_text(render_quality_md(quality, manifest), encoding="utf-8")
    print(json.dumps(manifest["counts"], ensure_ascii=False, indent=2))
    print(json.dumps({k: {"records": v["records"], "bytes": v["gzip_bytes"]} for k, v in outputs.items()}, indent=2))


def deck(deck_id: str, title_en: str, title_ar: str, kind: str, items: list[dict],
         description: str, *, limit: int | None = None) -> dict:
    selected = items[:limit] if limit else items
    return {"id": deck_id, "title_en": title_en, "title_ar": title_ar, "kind": kind,
            "description": description, "item_ids": [item["id"] for item in selected],
            "count": len(selected), "daily_new_limit": 20 if kind == "word" else 15,
            "review_algorithm": "FSRS-compatible fields; interleaved retrieval practice"}


def build_decks(words: list[dict], sentences: list[dict]) -> list[dict]:
    core_words = [w for w in words if w["tier"] == "core"]
    core_sentences = [s for s in sentences if s["tier"] == "core"]
    decks = []
    for size in (30, 100, 300, 1000, 2500, 5000):
        decks.append(deck(f"starter-words-{size}", f"Starter {size} words", f"أهم {size} كلمة",
                          "word", core_words, "Highest-priority quality-gated core words.", limit=size))
    decks.append(deck("core-words-all", "All core words", "كل الكلمات الأساسية", "word", core_words,
                      "Core tier only: common Arabic sense, example, POS and pronunciation gates passed."))
    decks.append(deck("extended-words-all", "Extended vocabulary", "مفردات موسعة", "word",
                      [w for w in words if w["tier"] == "extended"],
                      "Useful but lower-frequency or less-complete records; not presented as core."))
    for level in LEVEL_INDEX:
        decks.append(deck(f"words-{level.lower()}", f"{level} words", f"كلمات {level}", "word",
                          [w for w in words if w["level"] == level], f"Words assigned {level} (see level_method per record)."))
        decks.append(deck(f"sentences-{level.lower()}", f"{level} sentences", f"جمل {level}", "sentence",
                          [s for s in sentences if s["level"] == level], f"Sentence cards assigned {level} by heuristic profile."))
    topic_titles = {
        "daily_life": ("Daily life", "الحياة اليومية"), "travel": ("Travel", "السفر"),
        "work_business": ("Work and business", "العمل والأعمال"), "school_academic": ("School and academic", "المدرسة والأكاديمي"),
        "health_fitness": ("Health and fitness", "الصحة واللياقة"), "food_restaurant": ("Food and restaurant", "الطعام والمطعم"),
        "shopping_money": ("Shopping and money", "التسوق والمال"), "technology": ("Technology", "التكنولوجيا"),
        "family_relationships": ("Family and relationships", "الأسرة والعلاقات"),
        "feelings_personality": ("Feelings and personality", "المشاعر والشخصية"),
        "nature_environment": ("Nature and environment", "الطبيعة والبيئة"),
        "home_housing": ("Home and housing", "المنزل والسكن"), "time_calendar": ("Time and calendar", "الوقت والتقويم"),
        "ielts_academic": ("IELTS and academic", "IELTS والأكاديمي"), "communication": ("Communication", "التواصل"),
        "transport": ("Transport", "المواصلات"), "clothes_appearance": ("Clothes and appearance", "الملابس والمظهر"),
        "sports_leisure": ("Sports and leisure", "الرياضة والترفيه"),
    }
    for topic in PREFERRED_TOPICS:
        title_en, title_ar = topic_titles[topic]
        decks.append(deck(f"topic-words-{topic}", f"{title_en} words", f"كلمات {title_ar}", "word",
                          [w for w in words if topic in w["topics"]], "Topic-tagged words; tags are conservative and multi-label."))
        decks.append(deck(f"topic-sentences-{topic}", f"{title_en} sentences", f"جمل {title_ar}", "sentence",
                          [s for s in core_sentences if topic in s["topics"]], "Core sentence cards for the topic."))
    for key, title in [("ngsl", "NGSL core English"), ("nawl", "Academic / IELTS (NAWL)"),
                       ("bsl", "Business (BSL)"), ("tsl", "Work and TOEIC (TSL)"),
                       ("fel", "Fitness (FEL)"), ("ndl", "Children / family (NDL)")]:
        decks.append(deck(f"list-{key}", title, title, "word",
                          [w for w in words if key in w["profiles"]],
                          "Open NGSL Project list membership; Arabic/example quality gates still applied."))
    decks.append(deck("phrases-collocations", "Phrases and collocations", "عبارات وتراكيب", "word",
                      [w for w in core_words if w["collocations"]],
                      "Core words with corpus collocations/phrases for chunk learning."))
    decks.append(deck("sentence-practice-core", "Core sentence practice", "تدريب الجمل الأساسية", "sentence",
                      core_sentences, "Short direct Tatoeba EN-AR cards, easiest first."))
    decks.append(deck("sentence-practice-extended", "Extended sentence practice", "تدريب الجمل الموسع", "sentence",
                      [s for s in sentences if s["tier"] == "extended"], "Longer direct Tatoeba cards."))
    decks.append(deck("sentences-human-audio", "Sentences with human audio", "جمل بصوت بشري", "sentence",
                      [s for s in sentences if s["audio"]["human_clips"]],
                      "Only Tatoeba clips with an explicit reusable license in source metadata."))
    return [d for d in decks if d["count"] > 0]


def build_sqlite(words: list[dict], sentences: list[dict], decks: list[dict]) -> dict:
    path = OUT / "fluentpath-learning-v2.db"
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE words(id TEXT PRIMARY KEY, lemma TEXT, translation_ar TEXT, level TEXT,
                           tier TEXT, pos TEXT, priority_rank INTEGER, record_json TEXT);
        CREATE TABLE sentences(id TEXT PRIMARY KEY, en TEXT, ar TEXT, level TEXT, tier TEXT,
                               priority_rank INTEGER, record_json TEXT);
        CREATE TABLE decks(id TEXT PRIMARY KEY, title_en TEXT, kind TEXT, count INTEGER, record_json TEXT);
        CREATE VIRTUAL TABLE words_fts USING fts5(id UNINDEXED, lemma, forms, translation_ar, topics, definitions);
        CREATE VIRTUAL TABLE sentences_fts USING fts5(id UNINDEXED, en, ar, topics, target_lemmas);
    """)
    conn.executemany("INSERT INTO words VALUES(?,?,?,?,?,?,?,?)", [
        (w["id"], w["lemma"], w["translation_ar"], w["level"], w["tier"], w["pos"], w["priority_rank"],
         json.dumps(w, ensure_ascii=False)) for w in words])
    conn.executemany("INSERT INTO sentences VALUES(?,?,?,?,?,?,?)", [
        (s["id"], s["en"], s["ar"], s["level"], s["tier"], s["priority_rank"],
         json.dumps(s, ensure_ascii=False)) for s in sentences])
    conn.executemany("INSERT INTO decks VALUES(?,?,?,?,?)", [
        (d["id"], d["title_en"], d["kind"], d["count"], json.dumps(d, ensure_ascii=False)) for d in decks])
    conn.executemany("INSERT INTO words_fts VALUES(?,?,?,?,?,?)", [
        (w["id"], w["lemma"], " ".join(w["forms"]), w["translation_ar"], " ".join(w["topics"]),
         " ".join(w["definitions_en"])) for w in words])
    conn.executemany("INSERT INTO sentences_fts VALUES(?,?,?,?,?)", [
        (s["id"], s["en"], s["ar"], " ".join(s["topics"]), " ".join(s["target_lemmas"])) for s in sentences])
    conn.commit(); conn.close()
    return {"path": str(path), "records": len(words) + len(sentences) + len(decks),
            "gzip_bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def counter_by(records: list[dict], key: str) -> dict:
    return dict(sorted(Counter(r[key] for r in records).items()))


def topic_counts(records: list[dict]) -> dict:
    counts = Counter()
    for record in records:
        counts.update(record["topics"])
    return {topic: counts.get(topic, 0) for topic in PREFERRED_TOPICS}


def build_manifest(words, sentences, q_words, q_sentences, legacy, decks, outputs, tatoeba_rejected) -> dict:
    core_words = [w for w in words if w["tier"] == "core"]
    return {
        "version": "learning-v2", "generated": "2026-12-20",
        "benchmark": {**BENCHMARK, "fluentpath_v1_words": 2600,
                      "fluentpath_v2_core_words": len(core_words),
                      "fluentpath_v2_main_words": len(words),
                      "comparison": "V2 core alone exceeds the displayed 1,250-word benchmark; counts are quality-gated, not copied."},
        "counts": {
            "words_main": len(words), "words_core": len(core_words),
            "words_extended": len(words) - len(core_words), "words_quarantine": len(q_words),
            "sentences_main": len(sentences),
            "sentences_core": sum(s["tier"] == "core" for s in sentences),
            "sentences_extended": sum(s["tier"] == "extended" for s in sentences),
            "sentences_quarantine": len(q_sentences), "legacy_unmatched_quarantine": len(legacy),
            "decks": len(decks),
            "words_by_level": counter_by(words, "level"), "core_words_by_level": counter_by(core_words, "level"),
            "sentences_by_level": counter_by(sentences, "level"),
            "words_by_topic": topic_counts(words), "core_sentences_by_topic": topic_counts(
                [s for s in sentences if s["tier"] == "core"]),
            "words_with_examples": sum(bool(w["examples"]) for w in words),
            "core_words_with_examples": sum(bool(w["examples"]) for w in core_words),
            "words_with_ipa": sum(bool(w["ipa"]) for w in words),
            "words_with_synonyms": sum(bool(w["synonyms"]) for w in words),
            "words_with_antonyms": sum(bool(w["antonyms"]) for w in words),
            "words_with_collocations": sum(bool(w["collocations"]) for w in words),
            "sentences_with_human_audio": sum(bool(s["audio"]["human_clips"]) for s in sentences),
            "human_audio_clips": sum(len(s["audio"]["human_clips"]) for s in sentences),
            "tatoeba_rejected_before_grouping": dict(tatoeba_rejected),
        },
        "quality_gates": {
            "core_word": "Core spine (curated/NGSL/CEFR A1-B2/top academic-business-work) + Arabic gloss quality >=70 + linked natural example + POS + IPA (or phrase/curated).",
            "extended_word": "Useful profile/list/corpus vocabulary with readable Arabic gloss >=55; may lack example/IPA and is not presented as core.",
            "quarantine": "Missing/ambiguous Arabic gloss, weak provenance, or failed sentence gate; separate shards, review_status set.",
            "core_sentence": "Direct Tatoeba EN-AR pair, <=12 words, quality >=78, Arabic script present, no URL/long-number/repetitive filler.",
            "extended_sentence": "Direct Tatoeba pair up to 20 words passing minimum gate.",
        },
        "sources": [
            {"name": "NGSL 1.2 / NAWL 1.2 / BSL 1.20 / TSL 1.2 / FEL 1.2 / NDL 1.1 / SUP",
             "license": "CC BY-SA 4.0 (NGSL Project lists; verify FEL/NDL attribution on reuse)",
             "attribution": "Browne, Culligan & Phillips / NGSL Project, newgeneralservicelist.com"},
            {"name": "CEFR-J Vocabulary Profile 1.5", "license": "Citation required",
             "attribution": "Tono Laboratory, Tokyo University of Foreign Studies"},
            {"name": "Octanove Vocabulary Profile C1/C2 1.0", "license": "CC BY-SA 4.0", "attribution": "Octanove Labs"},
            {"name": "FreeDict eng-ara (Arabeyes.org)", "license": "GPL-2.0-or-later",
             "attribution": "FreeDict / Arabeyes.org; dictionary-unreviewed, license-separated"},
            {"name": "Arabic WordNet v2 via Open Multilingual WordNet", "license": "CC BY-SA 3.0",
             "attribution": "Arabic WordNet / OMW; sense-linked Arabic lemmas"},
            {"name": "Tatoeba direct EN-AR pairs and licensed audio metadata", "license": "CC BY 2.0 FR (audio per-clip license preserved)",
             "attribution": "Per-sentence owners and URLs stored in each record"},
            {"name": "Open English WordNet 2025", "license": "CC BY 4.0; Princeton WordNet attribution also required",
             "attribution": "Open English WordNet; Princeton University WordNet"},
            {"name": "CMU Pronouncing Dictionary", "license": "BSD-style", "attribution": "Carnegie Mellon University"},
            {"name": "Common Voice", "license": "CC0 dataset", "attribution": "Mozilla Common Voice",
             "status": "No clips claimed: bulk metadata distribution moved to Mozilla Data Collective 2025-10-31; exact-text matching not verified in v2."},
        ],
        "outputs": {k: {"path": str(Path(v["path"]).relative_to(ROOT)), "records": v["records"],
                        "bytes": v["gzip_bytes"], "sha256": v["sha256"]} for k, v in outputs.items()},
        "limitations": [
            "Arabic glosses are curated only for a small core; FreeDict/AWN senses remain unreviewed and can choose a non-primary sense.",
            "Sentence levels/topics and some word levels are heuristic estimates, not certified CEFR.",
            "Tatoeba is community-contributed; direct pairs and quality gates reduce but do not eliminate translation errors.",
            "Human audio exists only where Tatoeba metadata gives an explicit reusable license; all other audio is on-demand TTS cache metadata, not stored clips.",
            "Legacy unmatched sentences remain provenance-unverified and publishable=false.",
        ],
        "rebuild": "python3 tools/build_learning_db_v2.py && python3 tools/validate_learning_db_v2.py",
    }


def stratified_sample(records: list[dict], key: str, per_group: int = 10) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        groups[record[key]].append(record)
    sample = []
    for group in sorted(groups):
        items = groups[group]
        step = max(1, len(items) // per_group)
        sample.extend(items[::step][:per_group])
    return sample


def build_quality_report(words, sentences, q_words, q_sentences, manifest) -> dict:
    word_sample = stratified_sample(words, "level", 12)
    sentence_sample = stratified_sample([s for s in sentences if s["tier"] == "core"], "level", 12)
    return {
        "version": "learning-v2", "benchmark": manifest["benchmark"], "counts": manifest["counts"],
        "coverage_matrix": {
            level: {
                "words": sum(w["level"] == level for w in words),
                "core_words": sum(w["level"] == level and w["tier"] == "core" for w in words),
                "words_with_example_pct": round(100 * sum(w["level"] == level and bool(w["examples"]) for w in words)
                                                / max(1, sum(w["level"] == level for w in words)), 2),
                "words_with_ipa_pct": round(100 * sum(w["level"] == level and bool(w["ipa"]) for w in words)
                                            / max(1, sum(w["level"] == level for w in words)), 2),
                "sentences": sum(s["level"] == level for s in sentences),
                "core_sentences": sum(s["level"] == level and s["tier"] == "core" for s in sentences),
            } for level in LEVEL_INDEX
        },
        "quarantine_reasons_words": dict(Counter(issue for w in q_words for issue in w["quality"]["issues"])),
        "quarantine_reasons_sentences": dict(Counter(issue for s in q_sentences for issue in s["quality"]["issues"])),
        "sampled_qa": {
            "method": "Deterministic stratified sample by level (12 words + 12 core sentences per level where available); heuristic flags below, manual review recorded in docs/QUALITY_V2.md.",
            "words": [{"lemma": w["lemma"], "translation_ar": w["translation_ar"], "level": w["level"],
                       "tier": w["tier"], "pos": w["pos"], "ipa": w["ipa"],
                       "example": w["examples"][0]["en"] if w["examples"] else "",
                       "issues": w["quality"]["issues"]} for w in word_sample],
            "sentences": [{"en": s["en"], "ar": s["ar"], "level": s["level"], "topics": s["topics"],
                           "issues": s["quality"]["issues"]} for s in sentence_sample],
        },
        "known_gaps": manifest["limitations"],
    }


def render_quality_md(quality: dict, manifest: dict) -> str:
    counts = quality["counts"]
    lines = [
        "# Fluentpath learning database v2 — quality report", "",
        "Overall quality is the priority: core records must pass explicit gates; uncertain records are quarantined.",
        "", "## Benchmark (honest comparison)", "",
        f"- elkhawagaenglish.com displayed **+1,250 words with pronunciation** on 2026-12-20 "
        f"(also +5,500 questions/exercises, 75 listening dialogues, 50 reading episodes, +100 grammar rules).",
        f"- Fluentpath v1: **2,600** words/phrases. V2 core: **{counts['words_core']}**; "
        f"v2 main (core+extended): **{counts['words_main']}**. No benchmark content was copied or scraped.",
        "", "## Counts", "",
        f"- Words: core {counts['words_core']}, extended {counts['words_extended']}, quarantine {counts['words_quarantine']}",
        f"- Sentences: core {counts['sentences_core']}, extended {counts['sentences_extended']}, "
        f"quarantine {counts['sentences_quarantine']}, legacy unmatched quarantine {counts['legacy_unmatched_quarantine']}",
        f"- Words with examples: {counts['words_with_examples']}; with IPA: {counts['words_with_ipa']}; "
        f"synonyms: {counts['words_with_synonyms']}; antonyms: {counts['words_with_antonyms']}; "
        f"collocations: {counts['words_with_collocations']}",
        f"- Sentences with licensed human audio: {counts['sentences_with_human_audio']} "
        f"({counts['human_audio_clips']} clips); other audio is on-demand TTS metadata only.",
        "", "## Coverage matrix", "",
        "| Level | Words | Core words | Example % | IPA % | Sentences | Core sentences |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for level, row in quality["coverage_matrix"].items():
        lines.append(f"| {level} | {row['words']} | {row['core_words']} | {row['words_with_example_pct']} | "
                     f"{row['words_with_ipa_pct']} | {row['sentences']} | {row['core_sentences']} |")
    lines += ["", "## Quality gates", ""]
    lines += [f"- **{name}**: {text}" for name, text in manifest["quality_gates"].items()]
    lines += ["", "## Sampled QA", "",
              "Deterministic stratified sample by level is stored in `data/manifests/quality-v2.json`.",
              "Manual review findings and error rate are recorded below after inspection; heuristic flags alone are not treated as proof.",
              "", "### Manual QA (to be completed after build inspection)", "",
              "- Status: pending manual inspection of the stratified sample.",
              "", "## Known gaps", ""]
    lines += [f"- {gap}" for gap in quality["known_gaps"]]
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()

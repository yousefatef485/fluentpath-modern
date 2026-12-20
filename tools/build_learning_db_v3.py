#!/usr/bin/env python3
"""Build Fluentpath v3 expansion from legally reusable global open sources.

Collections (all license-separated, tier-labeled, deduped vs v2/offline-dict):
- idioms/phrasal verbs/proverbs: Wiktionary via Kaikki (CC BY-SA 4.0)
- formal/academic sentences: UNPC via OPUS (public domain, UN acknowledgement)
- grammar reference: Wikibooks "English Grammar" (CC BY-SA)
- graded reading: Aesop's Fables, Project Gutenberg #21 (public domain)
- WordNet examples: Open English WordNet 2025 (CC BY 4.0)
Tatoeba EN-AR is exhausted by v2 (all 48,813 direct pairs used); no new pairs.
"""
import gzip, hashlib, json, os, re, urllib.request, zipfile
from collections import Counter

ROOT = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw")
MOBILE = os.path.join(PROC, "mobile-v3")
UA = {"User-Agent": "FluentpathModern/3.0 (open-data learning DB)"}
PARTICLES = {"up","down","out","in","on","off","away","back","over","through",
             "along","around","about","after","into","for","with","at","by","from"}
BAD_TAGS = {"vulgar","obsolete","archaic","slang","form-of","offensive","derogatory"}
BAD_GLOSS = re.compile(r"^(alternative form of|synonym of|initialism of|eggcorn of|"
                       r"third-person|present participle|past participle|"
                       r"simple past|plural of|comparative of|superlative of)", re.I)


def hid(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]


def fetch(url, cache):
    if os.path.exists(cache) and os.path.getsize(cache) > 1000:
        return open(cache, "rb").read()
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "wb").write(data)
    return data


def write_jsonl_gz(name, rows):
    path = os.path.join(PROC, name)
    with gzip.open(path, "wt") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


def write_mobile(name, rows):
    os.makedirs(MOBILE, exist_ok=True)
    path = os.path.join(MOBILE, name)
    with gzip.open(path, "wt") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(path)


def existing_lemmas():
    lemmas = set()
    for l in gzip.open(os.path.join(PROC, "learning-words-v2.jsonl.gz"), "rt"):
        lemmas.add(json.loads(l)["lemma"].lower())
    meta = json.load(open(os.path.join(PROC, "offline-dict", "meta.json")))
    return lemmas, meta["total"]


# ---------- 1. Idioms / phrasal verbs / proverbs (Kaikki) ----------
def build_idioms(existing):
    rows, quarantine = [], []
    seen = set()
    ngsl = set()
    stats = os.path.join(RAW, "open_profiles", "NGSL_12_stats.csv")
    if os.path.exists(stats):
        for line in open(stats, encoding="utf-8", errors="ignore").readlines()[1:]:
            ngsl.add(line.split(",")[0].strip().lower())
    sources = [("phrase", "idiom"), ("proverb", "proverb"),
               ("prep_phrase", "phrase"), ("verb", "phrasal_verb")]
    for fname, kind in sources:
        path = os.path.join(RAW, "kaikki", fname + ".jsonl")
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            word = r.get("word", "").strip()
            low = word.lower()
            if kind == "phrasal_verb":
                parts = low.split()
                if len(parts) not in (2, 3) or parts[-1] not in PARTICLES:
                    continue
                if parts[0] not in ngsl and not any(
                        t.get("code") == "ar" for t in r.get("translations", [])):
                    continue
            if not word or len(word) > 60 or low in seen or low in existing:
                continue
            if word.isupper() and len(word) <= 5:
                quarantine.append({"expression": word, "reason": "initialism"})
                continue
            senses = [s for s in r.get("senses", []) if s.get("glosses")]
            if not senses:
                continue
            tags = {t for s in senses for t in s.get("tags", [])}
            gloss = senses[0]["glosses"][0].strip()
            if tags & BAD_TAGS or BAD_GLOSS.match(gloss) or \
                    "used other than figuratively" in gloss.lower() or \
                    gloss.lower().startswith("alternative ") or \
                    "sexual intercourse" in gloss.lower() or \
                    low.startswith(("i'm ", "please ")) :
                quarantine.append({"expression": word, "reason": "form-of/vulgar/obsolete"})
                continue
            arabic = sorted({t["word"] for t in r.get("translations", [])
                             if t.get("code") == "ar" and t.get("word")})
            example = ""
            for s in senses:
                for e in s.get("examples", []):
                    if e.get("text") and len(e["text"]) <= 180:
                        example = e["text"].strip(); break
                if example:
                    break
            if kind == "phrasal_verb" and not example and not arabic:
                quarantine.append({"expression": word, "reason": "phrasal-no-example"})
                continue
            ipa = next((s["ipa"] for s in r.get("sounds", []) if s.get("ipa")), "")
            seen.add(low)
            level = "B1" if len(word.split()) <= 2 else ("B2" if len(word.split()) <= 4 else "C1")
            rows.append({
                "id": hid("idiom", low), "expression": word, "kind": kind,
                "gloss_en": gloss, "arabic": arabic, "example_en": example,
                "ipa": ipa, "level": level, "level_method": "heuristic_length",
                "tier": "extended", "review_status": "dictionary_unreviewed",
                "source": "Wiktionary via Kaikki/Wiktextract",
                "license": "CC BY-SA 4.0",
                "attribution": "Wiktionary contributors; kaikki.org",
            })
    rows.sort(key=lambda r: (r["kind"], r["expression"].lower()))
    return rows, quarantine


# ---------- 2. Formal/academic sentences (UNPC) ----------
def build_formal(cap=20000):
    tatoeba_en = set()
    for l in gzip.open(os.path.join(PROC, "learning-sentences-v2.jsonl.gz"), "rt"):
        tatoeba_en.add(json.loads(l)["en"].strip().lower())
    cands, seen = [], set()
    for l in gzip.open(os.path.join(PROC, "unpc-en-ar-1m.jsonl.gz"), "rt"):
        r = json.loads(l)
        en, ar = r["en"].strip(), r["ar"].strip()
        wc = len(en.split())
        if not (5 <= wc <= 12) or re.search(r"\d", en):
            continue
        if not en[0].isupper() or en[-1] not in ".?!" or en[0] in '*"(':
            continue
        if sum(c.isalpha() or c.isspace() for c in en) / len(en) < 0.9:
            continue
        ar = re.sub(r"^[٠-٩0-9]+\s*[-–]\s*", "", ar).strip()
        if "ـ" in ar:
            continue
        if len(ar.split()) < 3 or en.lower() in seen or en.lower() in tatoeba_en:
            continue
        seen.add(en.lower())
        cands.append((wc, en, ar))
    cands.sort(key=lambda x: (x[0], x[1].lower()))
    rows = []
    for i, (wc, en, ar) in enumerate(cands[:cap]):
        rows.append({
            "id": hid("formal", en.lower()), "en": en, "ar": ar,
            "level": "B2" if wc <= 9 else "C1",
            "level_method": "heuristic_formal_register", "tier": "formal",
            "topics": ["work_business", "ielts_academic"],
            "priority_rank": i + 1, "review_status": "source_direct_unreviewed",
            "source": "United Nations Parallel Corpus v1.0 via OPUS",
            "license": "Public domain with United Nations acknowledgement",
            "attribution": "United Nations (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016)",
        })
    return rows, len(cands)


# ---------- 3. Grammar reference (Wikibooks) ----------
def build_grammar():
    api = ("https://en.wikibooks.org/w/api.php?action=query&list=allpages"
           "&apprefix=English%20Grammar/&aplimit=100&format=json")
    data = json.loads(fetch(api, os.path.join(RAW, "wikibooks", "grammar-list.json")))
    titles = [p["title"] for p in data["query"]["allpages"]
              if "Test" not in p["title"] and "Appendix" not in p["title"]]
    rows = []
    for title in titles:
        url = ("https://en.wikibooks.org/w/api.php?action=query&prop=extracts"
               "&explaintext=1&format=json&titles=" +
               urllib.request.quote(title))
        cache = os.path.join(RAW, "wikibooks",
                             re.sub(r"[^A-Za-z0-9]+", "_", title) + ".json")
        d = json.loads(fetch(url, cache))
        extract = next(iter(d["query"]["pages"].values())).get("extract", "")
        text = re.sub(r"\n{3,}", "\n\n", extract).strip()
        if len(text) < 200:
            continue
        headings = re.findall(r"^==\s*(.+?)\s*==$", text, re.M)
        body = re.sub(r"^==.+?==$", "", text, flags=re.M).strip()
        rows.append({
            "id": hid("grammar", title), "title": title.split("/")[-1],
            "path": title, "level": "A2", "tier": "reference",
            "headings": headings[:12], "text": body[:4000],
            "url": "https://en.wikibooks.org/wiki/" + title.replace(" ", "_"),
            "source": "Wikibooks: English Grammar", "license": "CC BY-SA 4.0",
            "attribution": "Wikibooks contributors",
            "review_status": "source_unreviewed",
        })
    return rows


# ---------- 4. Graded reading (Gutenberg Aesop) ----------
def build_reading(cap=60):
    url = "https://www.gutenberg.org/cache/epub/21/pg21.txt"
    text = fetch(url, os.path.join(RAW, "gutenberg", "pg21.txt")).decode(
        "utf-8", errors="ignore")
    text = text.split("*** START OF")[1].split("***", 1)[1] if "*** START OF" in text else text
    text = text.split("*** END OF")[0]
    text = text.replace("\r\n", "\n")
    # Contents list gives exact fable titles (indented lines before body).
    contents = re.findall(r"^ ([A-Z][^\n]{3,68})$", text, re.M)
    titles = {t.strip() for t in contents
              if not t.strip().isupper() and "." not in t}
    body_start = text.rfind("AESOP’S FABLES")
    body_text = text[body_start:] if body_start > 0 else text
    fables, cur_title, cur = [], None, []
    for line in body_text.splitlines():
        s = line.strip()
        if s in titles:
            if cur_title and cur:
                fables.append((cur_title, " ".join(cur)))
            cur_title, cur = s, []
        elif cur_title and s:
            cur.append(s)
    if cur_title and cur:
        fables.append((cur_title, " ".join(cur)))
    rows, seen = [], set()
    for title, body in fables:
        body = re.sub(r"\s+", " ", body).strip()
        wc = len(body.split())
        if not (40 <= wc <= 180) or title.lower() in seen:
            continue
        if "moral" in title.lower() or wc < 40:
            continue
        seen.add(title.lower())
        sents = [s for s in re.split(r"(?<=[.!?])\s+", body) if s]
        avg = wc / max(len(sents), 1)
        rows.append({
            "id": hid("reading", title.lower()), "title": title, "text": body,
            "word_count": wc, "level": "B1" if avg <= 14 else "B2",
            "level_method": "heuristic_sentence_length", "tier": "reading",
            "source": "Aesop's Fables, Project Gutenberg #21",
            "license": "Public domain (Project Gutenberg edition)",
            "attribution": "Aesop; Project Gutenberg",
            "review_status": "source_unreviewed",
        })
        if len(rows) >= cap:
            break
    return rows


# ---------- 5. WordNet examples for v2 lemmas (OEWN) ----------
def build_wordnet_examples(existing):
    zpath = os.path.join(RAW, "oewn", "english-wordnet-2025-json.zip")
    rows, per_lemma = [], Counter()
    if not os.path.exists(zpath):
        return rows
    z = zipfile.ZipFile(zpath)
    for name in z.namelist():
        if name.startswith("entries") or not name.endswith(".json"):
            continue
        try:
            data = json.loads(z.read(name))
        except Exception:
            continue
        synsets = data.values() if isinstance(data, dict) else data
        for syn in synsets:
            if not isinstance(syn, dict):
                continue
            examples = syn.get("example") or syn.get("examples") or []
            if isinstance(examples, str):
                examples = [examples]
            members = syn.get("members") or syn.get("lemmas") or []
            gloss = (syn.get("definition") or [""])[0] if isinstance(
                syn.get("definition"), list) else syn.get("definition", "")
            for m in members:
                lemma = (m if isinstance(m, str) else m.get("lemma", "")).lower()
                if lemma not in existing or per_lemma[lemma] >= 2:
                    continue
                for ex in examples:
                    ex = ex.strip() if isinstance(ex, str) else ""
                    stem = lemma[:max(4, len(lemma) - 2)]
                    if 3 <= len(ex.split()) <= 25 and per_lemma[lemma] < 2 \
                            and stem in ex.lower():
                        rows.append({
                            "id": hid("wn", lemma, ex.lower()), "lemma": lemma,
                            "example_en": ex, "gloss_en": gloss,
                            "tier": "extended", "review_status": "source_unreviewed",
                            "source": "Open English WordNet 2025",
                            "license": "CC BY 4.0",
                            "attribution": "Open English WordNet; Princeton WordNet",
                        })
                        per_lemma[lemma] += 1
    # dedupe
    uniq = {r["id"]: r for r in rows}
    return sorted(uniq.values(), key=lambda r: r["lemma"])


def main():
    existing, dict_total = existing_lemmas()
    idioms, quarantine = build_idioms(existing)
    formal, formal_cands = build_formal()
    grammar = build_grammar()
    reading = build_reading()
    wn = build_wordnet_examples(existing)

    write_jsonl_gz("learning-idioms-v3.jsonl.gz", idioms)
    write_jsonl_gz("learning-formal-sentences-v3.jsonl.gz", formal)
    write_jsonl_gz("learning-grammar-v3.jsonl.gz", grammar)
    write_jsonl_gz("learning-reading-v3.jsonl.gz", reading)
    write_jsonl_gz("learning-wordnet-examples-v3.jsonl.gz", wn)
    write_jsonl_gz("learning-idioms-quarantine-v3.jsonl.gz", quarantine[:5000])

    sizes = {}
    sizes["idioms.json.gz"] = write_mobile("idioms.json.gz", [
        [r["id"], r["expression"], r["kind"], r["gloss_en"], r["arabic"],
         r["example_en"], r["ipa"], r["level"]] for r in idioms])
    half = len(formal) // 2
    for i, part in enumerate([formal[:half], formal[half:]]):
        sizes[f"formal-{i+1}.json.gz"] = write_mobile(f"formal-{i+1}.json.gz", [
            [r["id"], r["en"], r["ar"], r["level"], r["priority_rank"]] for r in part])
    sizes["grammar.json.gz"] = write_mobile("grammar.json.gz", [
        [r["id"], r["title"], r["level"], r["headings"], r["text"], r["url"]]
        for r in grammar])
    sizes["reading.json.gz"] = write_mobile("reading.json.gz", [
        [r["id"], r["title"], r["level"], r["word_count"], r["text"]]
        for r in reading])
    sizes["wordnet-examples.json.gz"] = write_mobile("wordnet-examples.json.gz", [
        [r["lemma"], r["example_en"], r["gloss_en"]] for r in wn])

    manifest = {
        "version": "learning-v3",
        "collections": {
            "idioms_phrasal_proverbs": {
                "count": len(idioms),
                "by_kind": dict(Counter(r["kind"] for r in idioms)),
                "by_level": dict(Counter(r["level"] for r in idioms)),
                "with_arabic": sum(1 for r in idioms if r["arabic"]),
                "with_example": sum(1 for r in idioms if r["example_en"]),
                "quarantined_sampled": min(len(quarantine), 5000),
                "source": "Wiktionary via Kaikki/Wiktextract", "license": "CC BY-SA 4.0"},
            "formal_sentences": {
                "count": len(formal), "candidates_before_cap": formal_cands,
                "by_level": dict(Counter(r["level"] for r in formal)),
                "source": "UNPC via OPUS",
                "license": "Public domain with UN acknowledgement"},
            "grammar_reference": {
                "count": len(grammar), "source": "Wikibooks English Grammar",
                "license": "CC BY-SA 4.0"},
            "graded_reading": {
                "count": len(reading),
                "by_level": dict(Counter(r["level"] for r in reading)),
                "source": "Aesop's Fables, Project Gutenberg #21",
                "license": "Public domain"},
            "wordnet_examples": {
                "count": len(wn), "lemmas": len({r['lemma'] for r in wn}),
                "source": "Open English WordNet 2025", "license": "CC BY 4.0"},
        },
        "existing_searchable_words_before_v3": 9618 + dict_total,
        "mobile_chunks_bytes": sizes,
        "mobile_total_bytes": sum(sizes.values()),
        "notes": [
            "Tatoeba EN-AR exhausted by v2: all 48,813 direct pairs already used.",
            "Idioms have English glosses; Arabic only where Wiktionary provides it.",
            "Formal tier is UN register, labeled formal/academic, not conversational core.",
        ],
    }
    os.makedirs(os.path.join(ROOT, "data", "manifests"), exist_ok=True)
    json.dump(manifest, open(os.path.join(ROOT, "data", "manifests",
                                          "learning-v3.json"), "w"),
              ensure_ascii=False, indent=2)
    json.dump(manifest, open(os.path.join(MOBILE, "meta.json"), "w"),
              ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Stream Kaikki English Wiktionary JSONL, keep only v3-relevant entries.

Keeps entries with Arabic translations, or phrase/proverb POS, or
idiom/phrasal-verb categories. Output: data/raw/kaikki/kaikki-filtered.jsonl.gz
License of source data: CC BY-SA 4.0 (Wiktionary via Kaikki/Wiktextract).
"""
import gzip, json, os, sys, urllib.request

URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "kaikki",
                   "kaikki-filtered.jsonl.gz")
PHRASE_POS = {"phrase", "proverb", "adv_phrase", "prep_phrase"}


def keep(r):
    if r.get("lang_code") != "en":
        return False
    word = r.get("word", "")
    if not word or len(word) > 60:
        return False
    ar = [t for t in r.get("translations", []) if t.get("code") == "ar" and t.get("word")]
    cats = " ".join(c.get("name", "") for c in r.get("categories", [])).lower()
    if ar or r.get("pos") in PHRASE_POS or "idiom" in cats or "phrasal verb" in cats:
        return True
    return False


def compact(r):
    ar = sorted({t["word"] for t in r.get("translations", [])
                 if t.get("code") == "ar" and t.get("word")})
    senses = []
    for s in r.get("senses", [])[:4]:
        glosses = [g for g in s.get("glosses", []) if g][:2]
        if not glosses:
            continue
        examples = [e.get("text", "") for e in s.get("examples", [])
                    if e.get("text")][:2]
        senses.append({"gloss": glosses[0], "examples": examples,
                       "tags": s.get("tags", [])[:4]})
    ipa = ""
    for snd in r.get("sounds", []):
        if snd.get("ipa"):
            ipa = snd["ipa"]; break
    cats = [c.get("name", "") for c in r.get("categories", [])]
    return {"word": r["word"], "pos": r.get("pos", ""), "ipa": ipa,
            "arabic": ar, "senses": senses,
            "forms": sorted({f.get("form", "") for f in r.get("forms", [])
                             if f.get("form")})[:8],
            "categories": [c for c in cats if "idiom" in c.lower()
                           or "phrasal" in c.lower()][:4]}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "FluentpathModern/3.0 (open-data learning DB)"})
    n = kept = 0
    with urllib.request.urlopen(req) as resp, gzip.open(OUT, "wt") as out:
        for line in resp:
            n += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            if keep(r):
                c = compact(r)
                if c["senses"] or c["arabic"]:
                    out.write(json.dumps(c, ensure_ascii=False) + "\n")
                    kept += 1
            if n % 200000 == 0:
                print(f"scanned {n} kept {kept}", flush=True)
    print(f"DONE scanned {n} kept {kept} -> {OUT}")


if __name__ == "__main__":
    main()

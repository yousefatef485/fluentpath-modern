#!/usr/bin/env python3
"""Validate v3 outputs against manifest counts and quality gates."""
import gzip, json, os, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(ROOT, "data", "processed")

def load(name):
    return [json.loads(l) for l in gzip.open(os.path.join(PROC, name), "rt")]

def main():
    errors = []
    manifest = json.load(open(os.path.join(ROOT, "data", "manifests", "learning-v3.json")))
    cols = manifest["collections"]
    idioms = load("learning-idioms-v3.jsonl.gz")
    formal = load("learning-formal-sentences-v3.jsonl.gz")
    grammar = load("learning-grammar-v3.jsonl.gz")
    reading = load("learning-reading-v3.jsonl.gz")
    wn = load("learning-wordnet-examples-v3.jsonl.gz")
    checks = [(len(idioms), cols["idioms_phrasal_proverbs"]["count"], "idioms"),
              (len(formal), cols["formal_sentences"]["count"], "formal"),
              (len(grammar), cols["grammar_reference"]["count"], "grammar"),
              (len(reading), cols["graded_reading"]["count"], "reading"),
              (len(wn), cols["wordnet_examples"]["count"], "wordnet")]
    for got, want, name in checks:
        if got != want:
            errors.append(f"{name} count {got} != manifest {want}")
    for name, rows in [("idioms", idioms), ("formal", formal),
                       ("grammar", grammar), ("reading", reading)]:
        ids = [r["id"] for r in rows]
        if len(ids) != len(set(ids)):
            errors.append(f"{name} duplicate ids")
    exprs = [r["expression"].lower() for r in idioms]
    if len(exprs) != len(set(exprs)):
        errors.append("idiom duplicate expressions")
    v2 = {json.loads(l)["lemma"].lower() for l in
          gzip.open(os.path.join(PROC, "learning-words-v2.jsonl.gz"), "rt")}
    overlap = [e for e in exprs if e in v2]
    if overlap:
        errors.append(f"idioms overlap v2 lemmas: {overlap[:5]}")
    for r in idioms:
        if not r["gloss_en"] or not r["license"] or r["tier"] != "extended":
            errors.append(f"idiom gate fail {r['expression']}"); break
    for r in formal:
        if not (5 <= len(r["en"].split()) <= 12) or not r["ar"] or "ـ" in r["ar"]:
            errors.append(f"formal gate fail {r['en']}"); break
    ranks = [r["priority_rank"] for r in formal]
    if ranks != list(range(1, len(formal) + 1)):
        errors.append("formal ranks not contiguous")
    # mobile chunks parse and match
    mobile = os.path.join(PROC, "mobile-v3")
    for fname, want in [("idioms.json.gz", len(idioms)),
                        ("grammar.json.gz", len(grammar)),
                        ("reading.json.gz", len(reading)),
                        ("wordnet-examples.json.gz", len(wn))]:
        rows = json.load(gzip.open(os.path.join(mobile, fname), "rt"))
        if len(rows) != want:
            errors.append(f"mobile {fname} {len(rows)} != {want}")
    f1 = json.load(gzip.open(os.path.join(mobile, "formal-1.json.gz"), "rt"))
    f2 = json.load(gzip.open(os.path.join(mobile, "formal-2.json.gz"), "rt"))
    if len(f1) + len(f2) != len(formal):
        errors.append("mobile formal chunks mismatch")
    print(json.dumps({"idioms": len(idioms), "formal": len(formal),
                      "grammar": len(grammar), "reading": len(reading),
                      "wordnet_examples": len(wn), "errors": errors}, indent=2))
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()

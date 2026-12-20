import gzip, json, os, unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(ROOT, "data", "processed")


def load(name):
    return [json.loads(l) for l in gzip.open(os.path.join(PROC, name), "rt")]


@unittest.skipUnless(os.path.exists(os.path.join(PROC, "learning-idioms-v3.jsonl.gz")),
                     "v3 outputs not built")
class TestV3(unittest.TestCase):
    def test_manifest_counts(self):
        m = json.load(open(os.path.join(ROOT, "data", "manifests", "learning-v3.json")))
        self.assertEqual(len(load("learning-idioms-v3.jsonl.gz")),
                         m["collections"]["idioms_phrasal_proverbs"]["count"])
        self.assertEqual(len(load("learning-formal-sentences-v3.jsonl.gz")), 20000)

    def test_idiom_gates(self):
        rows = load("learning-idioms-v3.jsonl.gz")
        self.assertTrue(all(r["gloss_en"] and r["license"] == "CC BY-SA 4.0"
                            for r in rows))
        self.assertEqual(len({r["expression"].lower() for r in rows}), len(rows))

    def test_formal_gates(self):
        rows = load("learning-formal-sentences-v3.jsonl.gz")
        self.assertTrue(all(5 <= len(r["en"].split()) <= 12 for r in rows))
        self.assertTrue(all(r["tier"] == "formal" for r in rows))

    def test_reading_and_grammar(self):
        self.assertGreaterEqual(len(load("learning-reading-v3.jsonl.gz")), 50)
        self.assertGreaterEqual(len(load("learning-grammar-v3.jsonl.gz")), 15)

    def test_mobile_chunks(self):
        meta = json.load(open(os.path.join(PROC, "mobile-v3", "meta.json")))
        self.assertLess(meta["mobile_total_bytes"], 4_000_000)


if __name__ == "__main__":
    unittest.main()

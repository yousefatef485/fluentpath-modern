import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fluentpath_modern.audio import AudioRequest, estimate_storage_tb
from fluentpath_modern.enrich import enrich_word
from fluentpath_modern.io import iter_jsonl, write_jsonl_gz
from fluentpath_modern.normalize import normalize_arabic, normalize_english, stable_id
from fluentpath_modern.quality import classify_sentence_source, sentence_quality_flags
from fluentpath_modern.schema import SentenceEntry, WordEntry


class NormalizeTests(unittest.TestCase):
    def test_english_casefold_and_space(self):
        self.assertEqual(normalize_english("  Hello   WORLD "), "hello world")

    def test_arabic_diacritics_and_alef(self):
        self.assertEqual(normalize_arabic("إِلَى"), "الي")

    def test_stable_id_deterministic(self):
        self.assertEqual(stable_id("a", "b"), stable_id("a", "b"))
        self.assertNotEqual(stable_id("a", "b"), stable_id("a", "c"))


class SchemaTests(unittest.TestCase):
    def test_word_entry_dict(self):
        row = WordEntry(word="Journey", translation_ar="رحلة").to_dict()
        self.assertEqual(row["word_normalized"], "journey")
        self.assertTrue(row["id"])

    def test_sentence_entry_counts(self):
        row = SentenceEntry(en="I learn English.", ar="أتعلم الإنجليزية.").to_dict()
        self.assertEqual(row["en_word_count"], 3)


class QualityTests(unittest.TestCase):
    def test_template_classification(self):
        self.assertEqual(classify_sentence_source("Future Simple"), "template_generated")
        self.assertEqual(
            classify_sentence_source("Authentic"), "authentic_unverified_provenance"
        )

    def test_flags(self):
        self.assertIn("empty_ar", sentence_quality_flags("Hello.", ""))
        self.assertEqual(sentence_quality_flags("Hello there.", "مرحبًا بك."), [])


class AudioTests(unittest.TestCase):
    def test_cache_key_changes_with_voice(self):
        a = AudioRequest(text="Hello.", voice="a")
        b = AudioRequest(text="Hello.", voice="b")
        self.assertNotEqual(a.cache_key, b.cache_key)
        self.assertTrue(a.object_path.endswith(".opus"))

    def test_storage_estimate(self):
        self.assertAlmostEqual(estimate_storage_tb(10_000_000, 4, 24), 0.126, places=3)


class IoAndEnrichTests(unittest.TestCase):
    def test_jsonl_roundtrip_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl.gz"
            manifest = write_jsonl_gz(path, [{"a": 1}, {"a": 2}])
            self.assertEqual(manifest["records"], 2)
            self.assertEqual(len(manifest["sha256"]), 64)
            self.assertEqual(list(iter_jsonl(path)), [{"a": 1}, {"a": 2}])
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                self.assertEqual(json.loads(fh.readline()), {"a": 1})

    def test_enrich_word(self):
        dictionary = {"journey": [{"translation_ar": "رحلة", "source": "test", "license": "CC0"}]}
        row = enrich_word({"word": "Journey", "translation_ar": ""}, dictionary)
        self.assertEqual(row["translation_ar"], "رحلة")
        self.assertEqual(row["review_status"], "machine_or_dictionary_unreviewed")


if __name__ == "__main__":
    unittest.main()

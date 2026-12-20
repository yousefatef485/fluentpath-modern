import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from fluentpath_modern.learning import (  # noqa: E402
    audio_fields, choose_lemma, is_learnable_sentence, lemma_candidates,
    sentence_level, srs_fields, topics_for_terms,
)
from build_learning_db import build_sentences, build_words  # noqa: E402


class LearningTests(unittest.TestCase):
    def test_lemma_merging(self):
        dictionary = {"question": {}, "student": {}, "watch": {}, "need": {}}
        self.assertEqual(choose_lemma("questions", dictionary), "question")
        self.assertEqual(choose_lemma("students", dictionary), "student")
        self.assertEqual(choose_lemma("watching", dictionary), "watch")
        self.assertIn("need", lemma_candidates("needs"))

    def test_sentence_filter(self):
        self.assertTrue(is_learnable_sentence({"en": "I need help.", "ar": "أحتاج إلى مساعدة."})[0])
        self.assertFalse(is_learnable_sentence({"en": "Visit https://example.com now", "ar": "زر الموقع الآن"})[0])

    def test_topics_audio_srs(self):
        self.assertIn("school_learning", topics_for_terms({"school", "book"}))
        self.assertTrue(audio_fields("Hello")["cache_key"])
        self.assertEqual(srs_fields("word")["fsrs_state"]["state"], "new")

    def test_sentence_level_short_is_easy(self):
        freq = Counter({"i": 100, "need": 50, "help": 40})
        level, _ = sentence_level("I need help.", freq)
        self.assertEqual(level, "A1")

    def test_build_words_links_examples_and_phrases(self):
        import gzip, json, tempfile
        rows = [
            {"id": "s1", "en": "Thank you for your help.", "ar": "شكرًا لمساعدتك.",
             "source": "test", "source_id": "1", "license": "UNVERIFIED", "attribution": "test"},
            {"id": "s2", "en": "I need help today.", "ar": "أحتاج إلى مساعدة اليوم.",
             "source": "test", "source_id": "2", "license": "UNVERIFIED", "attribution": "test"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sentences.jsonl.gz"
            with gzip.open(path, "wt", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            sentences, _freq, _stats = build_sentences(path, {"ngsl": {}, "cefr": {}})
            words = build_words({}, sentences, 50, {"ngsl": {}, "cefr": {}})
        by_lemma = {w["lemma"]: w for w in words}
        self.assertIn("thank you", by_lemma)
        self.assertTrue(by_lemma["thank you"]["examples"])
        self.assertFalse(sentences[0]["publishable"])


if __name__ == "__main__":
    unittest.main()

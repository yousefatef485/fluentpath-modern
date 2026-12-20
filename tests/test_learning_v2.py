import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fluentpath_modern.learning_v2 import (
    arabic_gloss_quality, arpabet_to_ipa, sentence_content_flags, sentence_quality,
)


class LearningV2Tests(unittest.TestCase):
    def test_arpabet_to_ipa_stress_and_schwa(self):
        assert arpabet_to_ipa(["AH0", "B", "AW1", "T"]) == "əˈbaʊt"
        assert arpabet_to_ipa(["JH", "ER1", "N", "IY0"]) == "ˈdʒɝni"


    def test_gloss_quality_gates(self):
        assert arabic_gloss_quality("مدونة")[0] >= 90
        score, issues = arabic_gloss_quality("المفكّرة؛ الكحول؛ سجلّ خادم الويب؛ معنى آخر؛ معنى خامس")
        assert score < 70 and "many_senses" in issues
        assert arabic_gloss_quality("")[0] == 0


    def test_sentence_quality_and_content_flags(self):
        usable, score, _ = sentence_quality("I drink water every day.", "أشرب الماء كل يوم.")
        assert usable and score >= 78
        usable, _, issues = sentence_quality("Visit https://example.com now please today", "زر الموقع")
        assert not usable or "url_or_long_number" in issues
        assert "proper_name_present" in sentence_content_flags("Tom died yesterday.")
        assert "sensitive_or_specialist_content" in sentence_content_flags("Tom died yesterday.")
        assert sentence_content_flags("I drink water every day.") == []

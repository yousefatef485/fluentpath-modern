from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .normalize import normalize_arabic, normalize_english, normalize_text, stable_id


@dataclass
class WordEntry:
    word: str
    lang: str = "en"
    translation_ar: str = ""
    rank: int | None = None
    level: str = ""
    part_of_speech: str = ""
    ipa: str = ""
    source: str = ""
    source_id: str = ""
    license: str = ""
    translation_source: str = ""
    translation_confidence: float | None = None
    review_status: str = "unreviewed"

    def __post_init__(self) -> None:
        self.word = normalize_text(self.word)
        self.translation_ar = normalize_text(self.translation_ar)

    @property
    def id(self) -> str:
        return stable_id("word", self.lang, normalize_english(self.word), self.part_of_speech)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["id"] = self.id
        data["word_normalized"] = normalize_english(self.word)
        data["translation_ar_normalized"] = normalize_arabic(self.translation_ar)
        return data


@dataclass
class SentenceEntry:
    en: str
    ar: str
    level: str = ""
    category: str = ""
    source: str = ""
    source_id: str = ""
    license: str = ""
    attribution: str = ""
    quality_score: float | None = None
    review_status: str = "unreviewed"
    audio: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.en = normalize_text(self.en)
        self.ar = normalize_text(self.ar)

    @property
    def id(self) -> str:
        return stable_id("sentence", normalize_english(self.en), normalize_arabic(self.ar))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["id"] = self.id
        data["en_normalized"] = normalize_english(self.en)
        data["ar_normalized"] = normalize_arabic(self.ar)
        data["en_word_count"] = len(normalize_text(self.en).split())
        data["ar_word_count"] = len(normalize_text(self.ar).split())
        return data

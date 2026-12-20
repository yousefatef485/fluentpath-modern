from __future__ import annotations

import re

from .normalize import normalize_text

TEMPLATE_CATEGORIES = {
    "Future Simple",
    "Modals",
    "Prepositional",
    "Continuous",
    "Time Clause",
    "Infinitive",
    "Instrumental",
}
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN = re.compile(r"[A-Za-z]")


def classify_sentence_source(category: str) -> str:
    if category == "Authentic":
        return "authentic_unverified_provenance"
    if category in TEMPLATE_CATEGORIES:
        return "template_generated"
    return "unknown"


def sentence_quality_flags(en: str, ar: str) -> list[str]:
    flags: list[str] = []
    en_n, ar_n = normalize_text(en), normalize_text(ar)
    if not en_n:
        flags.append("empty_en")
    if not ar_n:
        flags.append("empty_ar")
    if en_n and not _LATIN.search(en_n):
        flags.append("en_no_latin")
    if ar_n and not _ARABIC.search(ar_n):
        flags.append("ar_no_arabic_script")
    if len(en_n) > 500:
        flags.append("en_too_long")
    if len(ar_n) > 500:
        flags.append("ar_too_long")
    if en_n and ar_n:
        ratio = max(len(en_n), len(ar_n)) / max(1, min(len(en_n), len(ar_n)))
        if ratio > 4:
            flags.append("length_ratio_suspicious")
    return flags

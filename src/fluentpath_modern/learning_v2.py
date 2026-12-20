"""Quality gates and enrichment helpers for learning database v2.

V2 deliberately separates *core* material from extended and quarantined
material.  A record is not promoted merely because a source contains it: the
Arabic sense must be readable/common enough for a learner, provenance must be
clear, and core words need a natural linked example (or be a curated function
word/phrase) plus pronunciation metadata.
"""
from __future__ import annotations

import re
from collections import Counter

from .learning import TOPIC_KEYWORDS as V1_TOPIC_KEYWORDS, tokens
from .normalize import normalize_arabic, normalize_english, normalize_text, stable_id

# Broader, still conservative keyword lexicon.  Multi-label is allowed; no tag
# means "not confidently tagged", never "off-topic".
TOPIC_KEYWORDS_V2: dict[str, set[str]] = {
    **{k: set(v) for k, v in V1_TOPIC_KEYWORDS.items()},
    "daily_life": set("morning evening night today tomorrow yesterday wake sleep breakfast lunch dinner home house room kitchen bathroom clean wash clothes key door window garden routine usually always sometimes".split()),
    "travel": set("travel trip airport plane flight train bus taxi ticket hotel passport map road street city country journey visit tourist luggage station drive walk near far direction left right".split()),
    "work_business": set("work job office business company manager employee customer meeting salary career interview project report email phone computer market sell buy price cost budget bank money".split()),
    "school_academic": set("school university student teacher class lesson book study learn teach exam homework research science history language grammar vocabulary question answer library degree course academic evidence theory method result analysis".split()),
    "health_fitness": set("health doctor hospital medicine sick ill pain fever cold cough body head heart exercise run walk gym fitness diet food water sleep tired hurt injury blood".split()),
    "food_restaurant": set("food restaurant menu breakfast lunch dinner coffee tea water bread rice meat chicken fish fruit vegetable hungry thirsty delicious cook kitchen bill order table".split()),
    "shopping_money": set("shop store market buy sell price cheap expensive money pay cash card bank budget cost discount bag clothes shoes customer receipt bill free".split()),
    "technology": set("computer phone internet website email message password photo video music movie online software data screen keyboard call send receive download application".split()),
    "family_relationships": set("family father mother parent brother sister son daughter child baby husband wife friend partner marry wedding love home people man woman boy girl".split()),
    "feelings_personality": set("happy sad angry afraid worried surprised glad sorry love hate hope wish feel feeling kind friendly shy brave honest patient careful funny serious".split()),
    "nature_environment": set("nature animal dog cat bird fish horse tree flower garden river sea ocean mountain rain snow sun moon star sky earth weather environment park forest".split()),
    "home_housing": set("home house apartment room kitchen bathroom bedroom living door window table chair bed sofa key rent garden floor wall roof clean wash".split()),
    "time_calendar": set("time today tomorrow yesterday morning afternoon evening night week month year hour minute second early late soon always often sometimes usually calendar date birthday".split()),
    "ielts_academic": set("academic research evidence theory method analysis result significant factor process system policy environment education technology health society economy culture development increase decrease compare contrast however therefore".split()),
    "communication": set("speak talk say tell ask answer listen hear read write language word sentence question conversation message phone email call explain understand mean".split()),
    "transport": set("car bus train plane bicycle boat road street drive travel ticket station airport traffic journey walk run stop turn left right map".split()),
    "clothes_appearance": set("clothes shirt dress shoes hat coat bag watch hair face eye beautiful tall short young old wear buy shop size color".split()),
    "sports_leisure": set("sport game play football tennis run swim exercise gym music movie book read travel party friend fun win team ball dance sing".split()),
}
# Keep v1 topic names available too (decks/docs continuity), while the new
# names above are the preferred learner-facing taxonomy.
for _old, _new in [
    ("greetings_social", "communication"), ("family_people", "family_relationships"),
    ("home_daily_life", "daily_life"), ("food_drink", "food_restaurant"),
    ("school_learning", "school_academic"), ("work_money", "work_business"),
    ("travel_places", "travel"), ("health_body", "health_fitness"),
    ("time_weather", "time_calendar"), ("feelings_opinions", "feelings_personality"),
    ("shopping_services", "shopping_money"), ("nature_animals", "nature_environment"),
    ("technology_communication", "technology"), ("actions_movement", "daily_life"),
]:
    TOPIC_KEYWORDS_V2[_old] = set(TOPIC_KEYWORDS_V2.get(_old, set())) | TOPIC_KEYWORDS_V2[_new]

ARPABET_TO_IPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɝ",
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "i",
    "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
    "OW": "oʊ", "OY": "ɔɪ", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ",
    "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v", "W": "w",
    "Y": "j", "Z": "z", "ZH": "ʒ",
}
_VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}


def arpabet_to_ipa(phones: list[str]) -> str:
    """Convert CMUdict ARPAbet (with stress digits) to broad IPA.

    Stress is placed before the syllable onset when it can be identified
    conservatively; otherwise before the stressed vowel.  Unstressed AH/ER
    become schwa/r-colored schwa, matching North American broad transcription.
    """
    cleaned: list[tuple[str, str]] = []
    for phone in phones:
        match = re.fullmatch(r"([A-Z]+)([0-2])?", phone)
        if not match:
            continue
        cleaned.append((match.group(1), match.group(2) or ""))
    out: list[str] = []
    for i, (phone, stress) in enumerate(cleaned):
        if stress in {"1", "2"} and phone in _VOWELS:
            # Walk back over a simple onset (up to two consonants) if the
            # preceding segment has not already received a stress mark.
            onset = 0
            j = i - 1
            while j >= 0 and cleaned[j][0] not in _VOWELS and onset < 2:
                onset += 1
                j -= 1
            insert_at = max(0, len(out) - onset)
            if insert_at == len(out) or out[insert_at] not in {"ˈ", "ˌ"}:
                out.insert(insert_at, "ˈ" if stress == "1" else "ˌ")
        if phone == "AH" and stress == "0":
            out.append("ə")
        elif phone == "ER" and stress == "0":
            out.append("ɚ")
        else:
            out.append(ARPABET_TO_IPA.get(phone, phone.lower()))
    return "".join(out)


def topics_v2(terms: set[str]) -> list[str]:
    return sorted(topic for topic, words in TOPIC_KEYWORDS_V2.items() if terms & words)


_ARCHAIC_OR_META = re.compile(
    r"(?:\b(?:archaic|obsolete|dialect|slang|vulgar|offensive)\b|"
    r"اسم علم|حرف جر|أداة تعريف|صيغة|جمع|مفرد|مذكر|مؤنث|"
    r"\(.*(?:قديم|مهجور|عامية).*\))",
    re.IGNORECASE,
)


def arabic_gloss_quality(translation: str) -> tuple[float, list[str]]:
    """Score 0-100 for learner-facing Arabic gloss readability/commonness.

    This is a gate, not a semantic proof: long multi-sense dictionary strings,
    meta labels, Latin fragments and punctuation-heavy glosses are penalized
    and quarantined or demoted unless curated/sense-linked.
    """
    text = normalize_text(translation)
    issues: list[str] = []
    score = 100.0
    if not text or not re.search(r"[\u0600-\u06ff]", text):
        return 0.0, ["missing_arabic"]
    if len(text) > 70:
        score -= 35; issues.append("gloss_too_long")
    elif len(text) > 48:
        score -= 18; issues.append("gloss_long")
    separators = text.count("؛") + text.count(";") + text.count("/")
    if separators >= 4:
        score -= 28; issues.append("many_senses")
    elif separators >= 2:
        score -= 14; issues.append("multiple_senses")
    if _ARCHAIC_OR_META.search(text):
        score -= 22; issues.append("archaic_or_meta_label")
    if re.search(r"[A-Za-z]{3,}", text):
        score -= 18; issues.append("latin_fragment")
    if text.count("(") + text.count(")") >= 4:
        score -= 10; issues.append("parenthetical_heavy")
    if len(text.split()) > 9:
        score -= 16; issues.append("gloss_wordy")
    return round(max(0.0, score), 2), issues


def sentence_quality(en: str, ar: str, *, max_words: int = 20) -> tuple[bool, float, list[str]]:
    """Gate for learner sentence cards; returns (usable, score, issues)."""
    en_n, ar_n = normalize_text(en), normalize_text(ar)
    toks = tokens(en_n)
    issues: list[str] = []
    score = 100.0
    if not en_n or not ar_n:
        return False, 0.0, ["missing_text"]
    if not 1 <= len(toks) <= max_words:
        issues.append("word_count_outside_range"); score -= 45
    if not re.search(r"[\u0600-\u06ff]", ar_n):
        issues.append("missing_arabic"); score -= 60
    if "�" in en_n + ar_n:
        issues.append("replacement_character"); score -= 60
    if re.search(r"https?://|www\.|@|#|\d{4,}", en_n + " " + ar_n):
        issues.append("url_or_long_number"); score -= 35
    if en_n and sum(c.isupper() for c in en_n) / max(1, sum(c.isalpha() for c in en_n)) > 0.65:
        issues.append("mostly_uppercase"); score -= 35
    ratio = max(len(en_n), len(ar_n)) / max(1, min(len(en_n), len(ar_n)))
    if ratio > 4.0:
        issues.append("length_ratio_suspicious"); score -= 35
    elif ratio > 3.2:
        issues.append("length_ratio_wide"); score -= 12
    if len(toks) > 12:
        issues.append("extended_length"); score -= 10
    if en_n.count('"') % 2 or en_n.count("(") != en_n.count(")"):
        issues.append("unbalanced_punctuation"); score -= 12
    # Repeated-token/template-looking fragments are not useful cards.
    if len(toks) >= 5 and Counter(toks).most_common(1)[0][1] / len(toks) > 0.45:
        issues.append("repetitive_tokens"); score -= 25
    usable = score >= 55 and "missing_arabic" not in issues and "word_count_outside_range" not in issues
    return usable, round(max(0.0, score), 2), issues


def stable_v2_id(kind: str, value: str) -> str:
    return stable_id("learning-v2", kind, normalize_english(value), length=24)


def clean_arabic_lemma(value: str) -> str:
    """Display form for Arabic WordNet lemmas (diacritics removed)."""
    return normalize_arabic(value).replace("_", " ").strip()


# Manual-QA overrides (2026-12-20 stratified sample): common sense first.
GLOSS_OVERRIDES_V2 = {
    "high": "عالٍ / مرتفع", "sometime": "في وقت ما", "morally": "أخلاقيًا",
    "concur": "يوافق / يتفق", "altruistic": "إيثاري / غير أناني",
    "cordon": "طوق / حاجز", "taciturnity": "قلة الكلام / الصمت",
    "blog": "مدونة", "key": "مفتاح؛ أساسي / مهم", "trip": "رحلة",
    "pound": "جنيه (عملة) / رطل", "psychologist": "عالم نفس / أخصائي نفسي",
    "allow": "يسمح", "lend": "يُعير / يُقرض", "comply": "يمتثل / يلتزم",
    "recruiter": "مسؤول توظيف", "scooter": "سكوتر / دراجة صغيرة بمحرك",
}
POS_OVERRIDES_V2 = {"key": "noun", "trip": "noun", "cordon": "noun", "blog": "noun"}

_SENSITIVE = re.compile(
    r"\b(?:kill|killed|murder|dead|die|died|death|shot|shoot|gun|gamble|gambling|"
    r"alcohol|beer|wine|drunk|bikini|sexy|god|lord|christian|muslim|jewish|church|mosque|bible|quran)\b",
    re.IGNORECASE,
)
_KNOWN_NAMES = {"tom", "ziri", "sami", "yanni", "layla", "fadil", "mary", "john", "james", "walid", "carlos", "janos", "martha", "matthew", "poe"}


def sentence_content_flags(en: str) -> list[str]:
    """Flags that demote a sentence from core (not necessarily quarantine)."""
    flags = []
    words = re.findall(r"[A-Za-z']+", en)
    lowered = [w.lower() for w in words]
    if _SENSITIVE.search(en):
        flags.append("sensitive_or_specialist_content")
    proper = sum(1 for i, w in enumerate(words) if i > 0 and w[:1].isupper() and w.lower() not in {"i"})
    if proper or set(lowered) & _KNOWN_NAMES:
        flags.append("proper_name_present")
    return flags

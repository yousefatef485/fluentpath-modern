"""Quality-first learning dataset construction.

The estimates in this module are deliberately transparent heuristics.  They
rank material for a learner; they are not certified CEFR assignments and do
not turn dictionary or provenance-unverified sentence data into reviewed or
publishable content.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .audio import AudioRequest
from .normalize import normalize_arabic, normalize_english, normalize_text, stable_id

TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")
LEVEL_METHOD = (
    "heuristic_v1: local everyday-sentence frequency/document frequency, "
    "word length and morphology; not a certified CEFR assignment"
)
SENTENCE_LEVEL_METHOD = (
    "heuristic_v1: sentence length, mean local token rarity and clause/"
    "contraction markers; not a certified CEFR assignment"
)

# FreeDict is useful breadth, but several very common entries are missing,
# archaic, or describe the letter/sense a learner does not need first.  These
# small, explicit overrides are Fluentpath-authored learning glosses.  They
# remain unreviewed until a human checks them in context.
CURATED_GLOSSES: dict[str, tuple[str, str]] = {
    "i": ("أنا", "pronoun"), "you": ("أنتَ / أنتِ / أنتم", "pronoun"),
    "he": ("هو", "pronoun"), "she": ("هي", "pronoun"), "it": ("هو / هي (لغير العاقل)", "pronoun"),
    "we": ("نحن", "pronoun"), "they": ("هم / هنّ", "pronoun"), "me": ("ـني / إيّاي", "pronoun"),
    "him": ("ـه / إيّاه", "pronoun"), "her": ("ـها / إيّاها؛ خاصتها", "pronoun"),
    "us": ("ـنا / إيّانا", "pronoun"), "them": ("ـهم / إيّاهم", "pronoun"),
    "my": ("خاصتي / ـي", "determiner"), "your": ("خاصتك / ـك", "determiner"),
    "his": ("خاصته / ـه", "determiner"), "our": ("خاصتنا / ـنا", "determiner"),
    "their": ("خاصتهم / ـهم", "determiner"), "the": ("الـ (أداة تعريف)", "determiner"),
    "a": ("أداة نكرة: واحد/واحدة بحسب السياق", "determiner"),
    "an": ("أداة نكرة قبل صوت متحرك", "determiner"), "this": ("هذا / هذه", "determiner"),
    "that": ("ذلك / تلك؛ أنَّ", "determiner"), "these": ("هؤلاء / هذه", "determiner"),
    "those": ("أولئك / تلك", "determiner"), "be": ("يكون", "verb"),
    "am": ("أكون", "verb"), "is": ("يكون / هي / هو بحسب السياق", "verb"),
    "are": ("يكونون / أنتَ تكون بحسب السياق", "verb"), "was": ("كان", "verb"),
    "were": ("كانوا / كنتَ بحسب السياق", "verb"), "been": ("كان / تمّ كونه", "verb"),
    "being": ("كون؛ كائن", "verb"), "have": ("يملك / عنده؛ فعل مساعد", "verb"),
    "has": ("يملك / عنده", "verb"), "had": ("كان عنده / امتلك", "verb"),
    "do": ("يفعل؛ فعل مساعد للسؤال والنفي", "verb"), "does": ("يفعل؛ فعل مساعد", "verb"),
    "did": ("فعلَ؛ فعل مساعد للماضي", "verb"), "done": ("تمّ / منجز", "verb"),
    "can": ("يستطيع / يمكنه", "modal verb"), "could": ("استطاع / يمكن أن", "modal verb"),
    "will": ("سوف / سـ", "modal verb"), "would": ("سوف / كان سيـ بحسب السياق", "modal verb"),
    "should": ("ينبغي أن / يجب أن", "modal verb"), "must": ("يجب أن", "modal verb"),
    "may": ("قد / يمكن أن", "modal verb"), "might": ("ربما / قد", "modal verb"),
    "shall": ("سوف / هل (للعرض)", "modal verb"), "to": ("إلى؛ علامة المصدر", "preposition"),
    "of": ("من / لـ (للإضافة)", "preposition"), "in": ("في", "preposition"),
    "on": ("على", "preposition"), "at": ("عند / في", "preposition"),
    "for": ("لأجل / لـ", "preposition"), "with": ("مع / بـ", "preposition"),
    "from": ("من", "preposition"), "by": ("بواسطة / قرب / بحلول", "preposition"),
    "about": ("عن / حوالي", "preposition"), "into": ("إلى داخل", "preposition"),
    "over": ("فوق / أكثر من / انتهى", "preposition"), "after": ("بعد", "preposition"),
    "before": ("قبل", "preposition"), "between": ("بين", "preposition"),
    "under": ("تحت", "preposition"), "through": ("عبر / خلال", "preposition"),
    "and": ("و", "conjunction"), "or": ("أو", "conjunction"), "but": ("لكن", "conjunction"),
    "if": ("إذا / لو", "conjunction"), "because": ("لأنّ", "conjunction"),
    "so": ("لذلك / جدًا بحسب السياق", "adverb"), "not": ("لا / ليس / لم بحسب السياق", "adverb"),
    "no": ("لا؛ ليس هناك", "determiner"), "yes": ("نعم", "interjection"),
    "what": ("ما / ماذا", "question word"), "where": ("أين", "question word"),
    "when": ("متى / عندما", "question word"), "why": ("لماذا", "question word"),
    "how": ("كيف / كم", "question word"), "who": ("من", "question word"),
    "which": ("أيّ", "question word"), "whose": ("لمن / خاصّ من", "question word"),
    "there": ("هناك؛ يوجد", "adverb"), "here": ("هنا", "adverb"),
    "now": ("الآن", "adverb"), "then": ("ثم / عندئذ", "adverb"),
    "very": ("جدًا", "adverb"), "too": ("أيضًا / أكثر مما ينبغي", "adverb"),
    "also": ("أيضًا", "adverb"), "just": ("فقط / للتوّ", "adverb"),
    "only": ("فقط", "adverb"), "really": ("حقًا / جدًا", "adverb"),
    "always": ("دائمًا", "adverb"), "never": ("أبدًا", "adverb"),
    "often": ("غالبًا", "adverb"), "sometimes": ("أحيانًا", "adverb"),
    "already": ("بالفعل / سبق أن", "adverb"), "still": ("ما زال / مع ذلك", "adverb"),
    "again": ("مرة أخرى", "adverb"), "together": ("معًا", "adverb"),
    "please": ("من فضلك", "interjection"), "thanks": ("شكرًا", "interjection"),
    "hello": ("مرحبًا", "interjection"), "hi": ("مرحبًا", "interjection"),
    "goodbye": ("إلى اللقاء", "interjection"), "sorry": ("آسف / عذرًا", "adjective"),
    "okay": ("حسنًا / لا بأس", "interjection"), "well": ("حسنًا؛ جيدًا", "adverb"),
    "want": ("يريد", "verb"), "need": ("يحتاج", "verb"), "like": ("يحب / يعجبه؛ مثل", "verb"),
    "love": ("يحب / يعشق", "verb"), "know": ("يعرف / يعلم", "verb"),
    "think": ("يعتقد / يفكّر", "verb"), "see": ("يرى / يشاهد", "verb"),
    "look": ("ينظر / يبدو", "verb"), "get": ("يحصل على / يصبح / يصل", "verb"),
    "go": ("يذهب", "verb"), "come": ("يأتي", "verb"), "take": ("يأخذ / يستغرق", "verb"),
    "make": ("يصنع / يجعل", "verb"), "give": ("يعطي", "verb"), "tell": ("يخبر / يقول لـ", "verb"),
    "say": ("يقول", "verb"), "ask": ("يسأل / يطلب", "verb"), "help": ("يساعد؛ مساعدة", "verb"),
    "work": ("يعمل؛ عمل", "verb"), "live": ("يعيش / يسكن", "verb"),
    "play": ("يلعب؛ مسرحية", "verb"), "eat": ("يأكل", "verb"), "drink": ("يشرب", "verb"),
    "buy": ("يشتري", "verb"), "speak": ("يتكلم", "verb"), "talk": ("يتحدث", "verb"),
    "listen": ("يستمع", "verb"), "read": ("يقرأ", "verb"), "write": ("يكتب", "verb"),
    "learn": ("يتعلم", "verb"), "teach": ("يعلّم", "verb"), "study": ("يدرس؛ دراسة", "verb"),
    "remember": ("يتذكر", "verb"), "forget": ("ينسى", "verb"), "understand": ("يفهم", "verb"),
    "try": ("يحاول / يجرّب", "verb"), "use": ("يستخدم", "verb"), "find": ("يجد", "verb"),
    "keep": ("يحتفظ / يستمر", "verb"), "let": ("يدع / يسمح", "verb"),
    "put": ("يضع", "verb"), "set": ("يضبط / يضع؛ مجموعة", "verb"),
    "meet": ("يقابل / يجتمع", "verb"), "call": ("يتصل / ينادي؛ مكالمة", "verb"),
    "wait": ("ينتظر", "verb"), "stop": ("يتوقف / يوقف", "verb"), "start": ("يبدأ", "verb"),
    "finish": ("ينهي / ينتهي", "verb"), "open": ("يفتح؛ مفتوح", "verb"),
    "close": ("يغلق؛ قريب", "verb"), "leave": ("يغادر / يترك", "verb"),
    "stay": ("يبقى / يقيم", "verb"), "bring": ("يحضر / يجلب", "verb"),
    "show": ("يعرض / يُري", "verb"), "pay": ("يدفع", "verb"), "send": ("يرسل", "verb"),
    "receive": ("يتلقى / يستلم", "verb"), "feel": ("يشعر", "verb"),
    "become": ("يصبح", "verb"), "happen": ("يحدث", "verb"), "believe": ("يعتقد / يصدق", "verb"),
    "hope": ("يأمل؛ أمل", "verb"), "wish": ("يتمنى؛ أمنية", "verb"),
    "mean": ("يعني / يقصد", "verb"), "seem": ("يبدو", "verb"),
    "good": ("جيد", "adjective"), "bad": ("سيئ", "adjective"), "new": ("جديد", "adjective"),
    "old": ("قديم / كبير في السن", "adjective"), "big": ("كبير", "adjective"),
    "small": ("صغير", "adjective"), "happy": ("سعيد", "adjective"), "sad": ("حزين", "adjective"),
    "easy": ("سهل", "adjective"), "hard": ("صعب / قاسٍ", "adjective"),
    "important": ("مهم", "adjective"), "right": ("صحيح / يمين / حق", "adjective"),
    "wrong": ("خاطئ", "adjective"), "sure": ("متأكد", "adjective"),
    "ready": ("جاهز / مستعد", "adjective"), "busy": ("مشغول", "adjective"),
    "free": ("حر / مجاني / متاح", "adjective"), "early": ("مبكرًا / مبكر", "adjective"),
    "late": ("متأخر", "adjective"), "young": ("صغير السن / شاب", "adjective"),
    "beautiful": ("جميل", "adjective"), "different": ("مختلف", "adjective"),
    "same": ("نفس / ذات", "adjective"), "other": ("آخر / أخرى", "adjective"),
    "first": ("أول / أولًا", "adjective"), "last": ("أخير / الماضي / يستمر", "adjective"),
    "next": ("التالي / القادم", "adjective"), "many": ("كثير (للمعدود)", "determiner"),
    "much": ("كثير (لغير المعدود)", "determiner"), "more": ("أكثر", "determiner"),
    "most": ("الأكثر / معظم", "determiner"), "some": ("بعض", "determiner"),
    "any": ("أيّ / بعض بحسب السياق", "determiner"), "all": ("كل / جميع", "determiner"),
    "every": ("كلّ واحد", "determiner"), "each": ("كلّ واحد على حدة", "determiner"),
    "one": ("واحد", "number"), "two": ("اثنان", "number"), "three": ("ثلاثة", "number"),
    "time": ("وقت / مرة", "noun"), "day": ("يوم", "noun"), "today": ("اليوم", "adverb"),
    "tomorrow": ("غدًا", "adverb"), "yesterday": ("أمس", "adverb"),
    "home": ("منزل / بيت؛ إلى البيت", "noun"), "house": ("منزل / بيت", "noun"),
    "people": ("ناس / أشخاص", "noun"), "man": ("رجل", "noun"), "woman": ("امرأة", "noun"),
    "child": ("طفل", "noun"), "children": ("أطفال", "noun"), "friend": ("صديق", "noun"),
    "family": ("عائلة / أسرة", "noun"), "school": ("مدرسة", "noun"),
    "book": ("كتاب", "noun"), "car": ("سيارة", "noun"), "water": ("ماء", "noun"),
    "food": ("طعام", "noun"), "money": ("مال / نقود", "noun"), "way": ("طريق / طريقة", "noun"),
    "thing": ("شيء", "noun"), "something": ("شيء ما", "pronoun"),
    "anything": ("أي شيء", "pronoun"), "everything": ("كل شيء", "pronoun"),
    "nothing": ("لا شيء", "pronoun"), "someone": ("شخص ما", "pronoun"),
    "everyone": ("كل شخص / الجميع", "pronoun"), "nobody": ("لا أحد", "pronoun"),
    "don't": ("لا (نفي في المضارع)", "contraction"), "doesn't": ("لا (مع he/she/it)", "contraction"),
    "didn't": ("لم", "contraction"), "can't": ("لا يستطيع", "contraction"),
    "won't": ("لن", "contraction"), "isn't": ("ليس", "contraction"),
    "aren't": ("ليسوا / لستَ بحسب السياق", "contraction"), "wasn't": ("لم يكن", "contraction"),
    "weren't": ("لم يكونوا", "contraction"), "haven't": ("لم / ليس عندي بحسب السياق", "contraction"),
    "hasn't": ("لم / ليس عنده بحسب السياق", "contraction"), "i'm": ("أنا أكون", "contraction"),
    "you're": ("أنت تكون / أنتم تكونون", "contraction"), "he's": ("هو يكون / عنده بحسب السياق", "contraction"),
    "she's": ("هي تكون / عندها بحسب السياق", "contraction"), "it's": ("إنه / إنها لغير العاقل", "contraction"),
    "we're": ("نحن نكون", "contraction"), "they're": ("هم يكونون", "contraction"),
    "i'll": ("سوف أنا", "contraction"), "you'll": ("سوف أنت", "contraction"),
    "we'll": ("سوف نحن", "contraction"), "i've": ("لقد أنا / عندي بحسب السياق", "contraction"),
    "let's": ("هيا بنا / دعنا", "contraction"), "that's": ("ذلك يكون", "contraction"),
    "what's": ("ما هو / ماذا", "contraction"), "there's": ("يوجد / هناك", "contraction"),
    "going": ("ذاهب / سيـ بحسب السياق", "verb form"), "gonna": ("سوف (عامية)", "contraction"),
    "wanna": ("يريد أن (عامية)", "contraction"),
    # Useful phrases, even when the sentence shard does not contain them.
    "thank you": ("شكرًا لك", "phrase"), "good morning": ("صباح الخير", "phrase"),
    "good afternoon": ("طاب يومك / مساء الخير", "phrase"), "good evening": ("مساء الخير", "phrase"),
    "good night": ("تصبح على خير", "phrase"), "how are you": ("كيف حالك؟", "phrase"),
    "i am fine": ("أنا بخير", "phrase"), "excuse me": ("عذرًا / لو سمحت", "phrase"),
    "of course": ("بالطبع", "phrase"), "a lot": ("كثيرًا / الكثير", "phrase"),
    "a little": ("قليلًا / قليل", "phrase"), "right now": ("الآن فورًا", "phrase"),
    "every day": ("كل يوم", "phrase"), "last night": ("الليلة الماضية", "phrase"),
    "next week": ("الأسبوع القادم", "phrase"), "how much": ("كم الثمن / كم مقدار", "phrase"),
    "how many": ("كم عدد", "phrase"), "over there": ("هناك", "phrase"),
    "in front of": ("أمام", "phrase"), "next to": ("بجوار", "phrase"),
    "far from": ("بعيد عن", "phrase"), "look for": ("يبحث عن", "phrasal verb"),
    "wake up": ("يستيقظ", "phrasal verb"), "get up": ("ينهض من النوم", "phrasal verb"),
    "sit down": ("يجلس", "phrasal verb"), "stand up": ("يقف", "phrasal verb"),
    "come back": ("يعود", "phrasal verb"), "go back": ("يرجع", "phrasal verb"),
    "turn on": ("يشغّل", "phrasal verb"), "turn off": ("يطفئ / يغلق", "phrasal verb"),
    "take care": ("اعتنِ بنفسك", "phrase"), "no problem": ("لا مشكلة", "phrase"),
    "i don't know": ("لا أعرف", "phrase"), "i understand": ("أنا أفهم", "phrase"),
    "i don't understand": ("أنا لا أفهم", "phrase"), "can you help me": ("هل يمكنك مساعدتي؟", "phrase"),
}

IRREGULAR_LEMMAS = {
    "went": "go", "gone": "go", "came": "come", "saw": "see", "seen": "see",
    "took": "take", "taken": "take", "made": "make", "gave": "give", "given": "give",
    "told": "tell", "said": "say", "got": "get", "gotten": "get", "knew": "know",
    "known": "know", "thought": "think", "brought": "bring", "bought": "buy",
    "taught": "teach", "caught": "catch", "found": "find", "left": "leave",
    "felt": "feel", "kept": "keep", "slept": "sleep", "spoke": "speak",
    "spoken": "speak", "wrote": "write", "written": "write", "read": "read",
    "ate": "eat", "eaten": "eat", "drank": "drink", "ran": "run", "sat": "sit",
    "stood": "stand", "met": "meet", "paid": "pay", "sent": "send", "spent": "spend",
    "built": "build", "lost": "lose", "won": "win", "began": "begin", "begun": "begin",
    "broke": "break", "broken": "break", "chose": "choose", "chosen": "choose",
    "drove": "drive", "driven": "drive", "forgot": "forget", "forgotten": "forget",
    "grew": "grow", "grown": "grow", "heard": "hear", "held": "hold", "led": "lead",
    "lent": "lend", "meant": "mean", "rode": "ride", "rose": "rise", "sang": "sing",
    "sold": "sell", "shook": "shake", "shone": "shine", "shot": "shoot", "stole": "steal",
    "swam": "swim", "threw": "throw", "understood": "understand", "wore": "wear",
    "worn": "wear", "children": "child", "men": "man", "women": "woman",
    "people": "person", "feet": "foot", "teeth": "tooth", "mice": "mouse",
    "geese": "goose", "lives": "life", "wives": "wife", "knives": "knife",
    "better": "good", "best": "good", "worse": "bad", "worst": "bad",
    "more": "much", "most": "much", "less": "little", "least": "little",
}

# Topic tags are intentionally keyword-based and conservative.  A word or
# sentence can have several tags; absence means "not confidently tagged", not
# that it has no topic.
TOPIC_KEYWORDS: dict[str, set[str]] = {
    "greetings_social": set("hello hi goodbye please thanks thank sorry welcome friend friends meet meeting visit party birthday gift name morning evening night".split()),
    "family_people": set("family father mother parent parents brother sister son daughter child children baby husband wife man woman person people boy girl friend friends teacher student doctor".split()),
    "home_daily_life": set("home house room kitchen bathroom bedroom door window table chair bed key garden clean wash cook sleep wake morning night clothes shirt shoes".split()),
    "food_drink": set("food eat breakfast lunch dinner restaurant coffee tea water milk bread rice meat fish fruit apple banana hungry thirsty drink cook kitchen menu bill delicious".split()),
    "school_learning": set("school student teacher class lesson book read write study learn teach english language word question answer exam homework university library dictionary speak listen".split()),
    "work_money": set("work job office money pay buy sell price cost cheap expensive bank business company meeting manager employee salary market shop store bill free".split()),
    "travel_places": set("travel trip train bus car plane airport station road street city country hotel ticket map drive walk near far place visit journey".split()),
    "health_body": set("doctor hospital sick ill pain head body eye eyes hand hands foot feet heart medicine health tired hungry thirsty sleep hurt fever cold".split()),
    "time_weather": set("time day today tomorrow yesterday morning afternoon evening night week month year hour minute early late soon weather rain snow sun sunny cold hot wind summer winter spring autumn".split()),
    "feelings_opinions": set("happy sad angry afraid love like hate hope wish believe think know feel good bad beautiful important interesting difficult easy fun sorry glad worried surprised".split()),
    "shopping_services": set("shop store buy sell price money cheap expensive bag clothes shoes phone computer book market customer service help open close ticket bill".split()),
    "nature_animals": set("dog cat bird fish horse animal tree flower garden river sea mountain rain snow sun moon star sky earth nature park".split()),
    "technology_communication": set("phone computer internet email message call send receive photo video music movie television tv radio online website password".split()),
    "actions_movement": set("go come walk run sit stand open close take bring give put get move stop start finish wait look listen speak talk read write eat drink sleep wake buy pay help".split()),
}

PROPER_NAME_STOP = {
    "tom", "mary", "john", "japan", "japanese", "english", "french", "american",
    "paris", "london", "china", "chinese", "korea", "korean", "germany", "german",
    "spain", "spanish", "italy", "italian", "russia", "russian", "india", "indian",
    "canada", "canadian", "australia", "australian", "egypt", "egyptian", "arabic",
    "lincoln", "boston", "tokyo", "europe", "european", "africa", "asia",
}
# Language/nationality words can be useful, but they should not crowd the
# first core merely because the legacy sentence shard repeats them.
LOW_PRIORITY = PROPER_NAME_STOP | {"idiot", "stupid", "damn", "hell", "murder", "kill", "dead", "gun"}


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(normalize_english(text))


def lemma_candidates(token: str) -> list[str]:
    """Ordered, conservative lemma guesses for matching local dictionary rows."""
    token = normalize_english(token)
    out: list[str] = []

    def add(value: str) -> None:
        if value and value not in out:
            out.append(value)

    add(IRREGULAR_LEMMAS.get(token, ""))
    # Derived candidates are added before the surface form below so that
    # questions/students/watching merge into question/student/watch when
    # those lemmas exist locally, instead of becoming separate cards.
    if token.endswith("'s"):
        add(token[:-2])
    if token.endswith("ies") and len(token) > 4:
        add(token[:-3] + "y")
    if token.endswith("ves") and len(token) > 4:
        add(token[:-3] + "f")
        add(token[:-3] + "fe")
    if token.endswith("es") and len(token) > 3:
        add(token[:-2])
    if token.endswith("s") and not token.endswith(("ss", "us", "is")) and len(token) > 3:
        add(token[:-1])
    if token.endswith("ing") and len(token) > 5:
        stem = token[:-3]
        add(stem)
        add(stem + "e")
        if len(stem) > 2 and stem[-1] == stem[-2]:
            add(stem[:-1])
    if token.endswith("ied") and len(token) > 4:
        add(token[:-3] + "y")
    if token.endswith("ed") and len(token) > 4:
        stem = token[:-2]
        add(stem)
        add(stem + "e")
        add(token[:-1])
        if len(stem) > 2 and stem[-1] == stem[-2]:
            add(stem[:-1])
    if token.endswith("er") and len(token) > 4:
        add(token[:-2])
        add(token[:-1])
    if token.endswith("est") and len(token) > 5:
        add(token[:-3])
        add(token[:-2])
    if token.endswith("ly") and len(token) > 4:
        add(token[:-2])
    add(token)
    return out


def choose_lemma(token: str, dictionary: dict[str, dict]) -> str:
    if token in CURATED_GLOSSES:
        return token
    for candidate in lemma_candidates(token):
        if candidate in CURATED_GLOSSES or candidate in dictionary:
            return candidate
    return token


def topics_for_terms(terms: set[str]) -> list[str]:
    return sorted(topic for topic, words in TOPIC_KEYWORDS.items() if terms & words)


def infer_pos(lemma: str, curated_pos: str = "") -> tuple[str, str]:
    if curated_pos:
        return curated_pos, "curated_v1"
    if " " in lemma:
        return "phrase", "form_heuristic_v1"
    if lemma.endswith("ly") and len(lemma) > 4:
        return "adverb", "suffix_heuristic_v1"
    if lemma.endswith(("tion", "sion", "ness", "ment", "ity", "ance", "ence", "ship", "dom")):
        return "noun", "suffix_heuristic_v1"
    if lemma.endswith(("ous", "ful", "less", "able", "ible", "ive", "al", "ic")):
        return "adjective", "suffix_heuristic_v1"
    if lemma.endswith(("ize", "ise", "ify", "ate")) and len(lemma) > 5:
        return "verb", "suffix_heuristic_v1"
    return "unknown", "not_available_in_source"


def word_level(rank: int, lemma: str, frequency: int) -> tuple[str, float]:
    """Map priority rank to a rough learning band.

    Rank is the primary signal because the local corpus is small.  Length is
    only a tie-breaker/difficulty component, never presented as CEFR truth.
    """
    if rank <= 500:
        level = "A1"
    elif rank <= 1200:
        level = "A2"
    elif rank <= 2200:
        level = "B1"
    elif rank <= 3200:
        level = "B2"
    else:
        level = "C1"
    difficulty = min(100.0, 8 + 18 * math.log10(rank + 1) + max(0, len(lemma) - 5) * 1.7)
    if frequency >= 50:
        difficulty -= 5
    return level, round(max(1.0, difficulty), 2)


def sentence_level(en: str, token_frequency: Counter[str]) -> tuple[str, float]:
    toks = tokens(en)
    if not toks:
        return "B2", 100.0
    rarity = sum(1.0 / math.sqrt(token_frequency.get(t, 0) + 1) for t in toks) / len(toks)
    clause_markers = sum(t in {"because", "although", "though", "which", "that", "if", "when", "while", "unless", "however"} for t in toks)
    contractions = sum("'" in t for t in toks)
    score = len(toks) * 4.2 + rarity * 28 + clause_markers * 5 - contractions * 0.7
    score = round(max(1.0, min(100.0, score)), 2)
    if score < 27:
        level = "A1"
    elif score < 39:
        level = "A2"
    elif score < 52:
        level = "B1"
    else:
        level = "B2"
    return level, score


def is_learnable_sentence(row: dict) -> tuple[bool, list[str]]:
    en, ar = normalize_text(row.get("en", "")), normalize_text(row.get("ar", ""))
    reasons: list[str] = []
    toks = tokens(en)
    if not 1 <= len(toks) <= 12:
        reasons.append("word_count_outside_1_12")
    if len(en) > 95 or len(ar) > 140:
        reasons.append("too_long_for_v1")
    if not ar or not re.search(r"[\u0600-\u06ff]", ar):
        reasons.append("missing_arabic")
    if "�" in en or "�" in ar:
        reasons.append("replacement_character")
    if re.search(r"https?://|www\.|@|#|\d{3,}", en + " " + ar):
        reasons.append("url_or_long_number")
    if en and sum(c.isupper() for c in en) / max(1, sum(c.isalpha() for c in en)) > 0.65:
        reasons.append("mostly_uppercase")
    if en and ar:
        ratio = max(len(en), len(ar)) / max(1, min(len(en), len(ar)))
        if ratio > 3.2:
            reasons.append("length_ratio_suspicious")
    # Names are not forbidden, but a sentence that is mostly a repeated name
    # pattern is less useful as a general practice card.
    if toks and sum(t in PROPER_NAME_STOP for t in toks) / len(toks) > 0.34:
        reasons.append("proper_name_heavy")
    return not reasons, reasons


def audio_fields(text: str) -> dict:
    req = AudioRequest(text=text)
    return {
        "text": text,
        "lang": req.lang,
        "voice": req.voice,
        "format": req.format,
        "cache_key": req.cache_key,
        "object_path": req.object_path,
        "status": "on_demand_not_pre_generated",
        "preferred_sources": [
            {"source": "Mozilla Common Voice exact-text human clip", "license": "CC0-1.0", "use": "lookup_if_available"},
            {"source": "LibriSpeech aligned reading", "license": "CC BY 4.0", "use": "listening_reference_not_word_pronunciation"},
            {"source": "licensed on-demand TTS cache", "license": "provider/model terms must be checked", "use": "fallback"},
        ],
    }


def srs_fields(card_type: str) -> dict:
    return {
        "card_type": card_type,
        "initial_interval_days": 1,
        "initial_ease_factor": 2.5,
        "suggested_daily_new_limit": 10 if card_type == "word" else 10,
        "review_prompt_en": "Recall the Arabic meaning, then use it in the example." if card_type == "word" else "Read aloud, recall the Arabic meaning, then shadow the audio.",
        "scheduler": "FSRS-compatible state fields; schedule with an open FSRS implementation",
        "fsrs_state": {"state": "new", "stability": None, "difficulty": None, "retrievability_target": 0.9, "reps": 0, "lapses": 0, "due_at": None, "last_review_at": None},
        "learning_design": ["retrieval_practice", "contextual_example", "audio_shadowing", "interleaved_topics", "daily_new_card_cap"],
    }


def stable_learning_id(kind: str, value: str) -> str:
    return stable_id("learning-v1", kind, normalize_english(value), length=24)


def translation_quality_penalty(translation: str) -> float:
    penalty = 0.0
    penalty += min(12.0, translation.count("؛") * 2.0 + translation.count(";") * 2.0)
    if len(translation) > 45:
        penalty += min(10.0, (len(translation) - 45) / 8)
    if " - " in translation:
        penalty += 5
    return penalty

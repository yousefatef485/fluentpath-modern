from __future__ import annotations

import hashlib
import html
import re
import unicodedata

_WS = re.compile(r"\s+")
_ARABIC_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")


def normalize_text(value: object) -> str:
    """Normalize text for identity/dedup without destroying display text."""
    text = unicodedata.normalize("NFKC", html.unescape(str(value or "")))
    text = text.replace("\u00a0", " ").strip()
    return _WS.sub(" ", text)


def normalize_english(value: object) -> str:
    return normalize_text(value).casefold()


def normalize_arabic(value: object) -> str:
    text = normalize_text(value)
    text = _ARABIC_DIACRITICS.sub("", text)
    return text.replace("إ", "ا").replace("أ", "ا").replace("آ", "ا").replace("ى", "ي")


def stable_id(*parts: object, length: int = 20) -> str:
    payload = "\x1f".join(normalize_text(p) for p in parts).encode("utf-8")
    return hashlib.blake2b(payload, digest_size=16).hexdigest()[:length]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

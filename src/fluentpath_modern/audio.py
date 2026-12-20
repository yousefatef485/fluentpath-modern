from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .normalize import normalize_text


@dataclass(frozen=True)
class AudioRequest:
    text: str
    lang: str = "en-US"
    voice: str = "default"
    speed: float = 1.0
    format: str = "opus"

    @property
    def cache_key(self) -> str:
        payload = "\x1f".join(
            [normalize_text(self.text), self.lang, self.voice, f"{self.speed:.2f}", self.format]
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @property
    def object_path(self) -> str:
        key = self.cache_key
        return f"audio/{self.lang}/{key[:2]}/{key[2:4]}/{key}.{self.format}"


def estimate_storage_tb(clips: int, seconds: float, kbps: float, overhead: float = 1.05) -> float:
    """Decimal TB for audio payloads. kbps is kilobits/sec."""
    bytes_total = clips * seconds * kbps * 1000 / 8 * overhead
    return bytes_total / 1_000_000_000_000

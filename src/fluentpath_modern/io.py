from __future__ import annotations

import gzip
import hashlib
import json
import urllib.request
from pathlib import Path
from typing import Iterable, Iterator

USER_AGENT = "FluentpathModern/0.1 (+data-pipeline)"


def fetch_bytes(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def load_json_gz_bytes(data: bytes) -> list[dict]:
    obj = json.loads(gzip.decompress(data))
    if not isinstance(obj, list):
        raise ValueError("Expected a JSON array")
    return obj


def iter_jsonl(path: str | Path) -> Iterator[dict]:
    p = Path(path)
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl_gz(path: str | Path, rows: Iterable[dict]) -> dict:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    raw_bytes = 0
    with gzip.open(p, "wt", encoding="utf-8", compresslevel=6) as fh:
        for row in rows:
            line = json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            fh.write(line)
            raw_bytes += len(line.encode("utf-8"))
            count += 1
    data = p.read_bytes()
    return {
        "path": str(p),
        "records": count,
        "raw_bytes": raw_bytes,
        "gzip_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }

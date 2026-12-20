#!/usr/bin/env python3
"""Generate a small verified English TTS sample batch with ffmpeg/libflite.

This is a pipeline proof, not the production voice. Production should use a
licensed neural TTS (e.g. Piper voices with checked licenses) behind the
on-demand cache described in docs/ARCHITECTURE.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fluentpath_modern.audio import AudioRequest, estimate_storage_tb  # noqa: E402

SAMPLES = [
    "Hello, how are you today?",
    "I would like to learn English step by step.",
    "The journey begins with a single word.",
    "Practice makes progress, not perfection.",
    "Where is the nearest train station?",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="examples/audio")
    ap.add_argument("--bitrate-kbps", type=int, default=24)
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for text in SAMPLES:
        req = AudioRequest(text=text, voice="flite-slt", format="opus")
        path = out / f"{req.cache_key[:16]}.opus"
        # ffmpeg flite source; escape single quotes for the filter argument.
        escaped = text.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"flite=text='{escaped}':voice=slt",
            "-c:a", "libopus", "-b:a", f"{args.bitrate_kbps}k", str(path),
        ]
        subprocess.run(cmd, check=True)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
             "-of", "json", str(path)],
            check=True, capture_output=True, text=True,
        )
        fmt = json.loads(probe.stdout)["format"]
        manifest.append({
            "text": text,
            "lang": req.lang,
            "voice": req.voice,
            "cache_key": req.cache_key,
            "object_path": req.object_path,
            "file": str(path),
            "duration_seconds": float(fmt["duration"]),
            "bytes": int(fmt["size"]),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "samples": len(manifest),
        "total_bytes": sum(m["bytes"] for m in manifest),
        "avg_duration_seconds": sum(m["duration_seconds"] for m in manifest) / len(manifest),
        "storage_tb_10m_at_24kbps_4s": estimate_storage_tb(10_000_000, 4, 24),
        "manifest": str(out / "manifest.json"),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

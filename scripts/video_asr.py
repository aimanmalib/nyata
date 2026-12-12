"""Transcribe the final film locally; compare each voice line with what the script reads (PRD 9.1 V6).

    uv run --with faster-whisper python scripts/video_asr.py <film.mp4> [out.json]

Uses the cached faster-whisper base.en model on the CPU (no network, no key). For each line in
video/filem.json the words heard between its start and the next line's start are compared with
the line's `baca` text from video/skrip.json; recall = share of the script's words heard
(best of the read text and the digit captions).
Prints the lines under MIN_RECALL; writes each line's transcript and recall to out.json
(default video/work/asr.json).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parents[1]
MIN_RECALL = 0.8
WORD = re.compile(r"[a-z0-9]+")


def words(text: str) -> list[str]:
    return WORD.findall(text.lower().replace("-", " "))


def main() -> int:
    film_path = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "video" / "work" / "asr.json"
    film = json.loads((ROOT / "video" / "filem.json").read_text(encoding="utf-8"))
    lines = json.loads((ROOT / "video" / "skrip.json").read_text(encoding="utf-8"))["baris"]
    # the voice reads `baca` (numbers as words); the transcriber writes digits, as the captions do
    script = {b["id"]: [b.get("baca") or b["sari"], b["sari"]] for b in lines}
    model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=2)
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(film_path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)
    segments, _ = model.transcribe(audio, language="en", word_timestamps=True, vad_filter=False)
    heard = [(w.start, w.word) for s in segments for w in (s.words or [])]
    starts = [v["mula"] for v in film["suara"]] + [film["tempoh"] + 1]
    rows, low = [], []
    for i, v in enumerate(film["suara"]):
        got = " ".join(w for t, w in heard if starts[i] - 0.3 <= t < starts[i + 1] - 0.3)
        have = set(words(got))
        shares = [sum(w in have for w in ws) / max(len(ws), 1) for ws in map(words, script[v["id"]])]
        recall = round(max(shares), 3)
        rows.append({"id": v["id"], "recall": recall, "heard": got.strip()})
        if recall < MIN_RECALL:
            low.append((v["id"], recall))
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"film": film_path.name, "min_recall": MIN_RECALL, "lines": rows}
    out.write_text(json.dumps(report, indent=1) + "\n")
    mean = round(sum(r["recall"] for r in rows) / len(rows), 3)
    print(json.dumps({"lines": len(rows), "mean_recall": mean, "low": low}))
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())

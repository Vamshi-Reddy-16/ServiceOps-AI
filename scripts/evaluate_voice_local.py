"""Bounded local Whisper smoke evaluation; does not claim speech accuracy."""

from __future__ import annotations

import io
import json
import platform
import time
import wave
from pathlib import Path

from serviceops_api.voice import transcribe_audio


def silent_wav(seconds: float = 0.5) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16_000)
        handle.writeframes(b"\x00\x00" * int(16_000 * seconds))
    return stream.getvalue()


def main() -> None:
    rows = []
    for language in ("en", "hi", "te"):
        started = time.perf_counter()
        result = transcribe_audio(silent_wav(), media_type="audio/wav", language=language)
        rows.append(
            {
                "language": language,
                "mode": result.mode,
                "model": result.model,
                "detected_language": result.language,
                "transcript": result.transcript,
                "latency_ms": result.latency_ms,
                "wall_clock_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        )
    report = {
        "evaluation": "local-whisper-silence-smoke",
        "hardware": f"{platform.system()}-{platform.machine()}",
        "audio_corpus": "synthetic silent WAV; no speech accuracy claim",
        "wer": None,
        "cer": None,
        "intent_accuracy": None,
        "limitations": [
            "No licensed/original speech corpus was available in the repository.",
            "WER/CER and code-switching quality require reference transcripts and are not measured by this smoke test.",
        ],
        "results": rows,
    }
    output = Path("docs/evidence/voice-local-smoke.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

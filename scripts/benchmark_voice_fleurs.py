"""Benchmark real Whisper models on a bounded, licensed FLEURS sample."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import time
from pathlib import Path

import pyarrow.parquet as pq

from serviceops_api.voice import transcribe_audio

LANGUAGES = {"en_us": "en", "hi_in": "hi", "te_in": "te"}
MODELS = ("tiny", "base", "small")


def normalize(value: str) -> str:
    return re.sub(r"[^\w\u0900-\u0d7f]+", " ", value.lower(), flags=re.UNICODE).strip()


def edit_distance(left: list[str], right: list[str]) -> int:
    row = list(range(len(right) + 1))
    for i, token in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, row[j] + 1, row[j - 1] + (token != other)))
        row = current
    return row[-1]


def error_rates(reference: str, hypothesis: str) -> tuple[float, float]:
    ref_words = normalize(reference).split()
    hyp_words = normalize(hypothesis).split()
    ref_chars = list(normalize(reference).replace(" ", ""))
    hyp_chars = list(normalize(hypothesis).replace(" ", ""))
    return (
        edit_distance(ref_words, hyp_words) / max(1, len(ref_words)),
        edit_distance(ref_chars, hyp_chars) / max(1, len(ref_chars)),
    )


def main(limit: int = 20) -> None:
    cache = Path("data/voice_cache/fleurs")
    samples = []
    provenance = {}
    for config, language in LANGUAGES.items():
        path = cache / f"{config}-validation.parquet"
        if not path.exists():
            raise SystemExit(f"Missing cached FLEURS file: {path}")
        table = pq.read_table(path, columns=["id", "num_samples", "transcription", "audio"]).slice(
            0, limit
        )
        provenance[config] = {
            "path": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for row in table.to_pylist():
            samples.append(
                {
                    "id": f"fleurs-{config}-{row['id']}",
                    "language": language,
                    "reference": row["transcription"],
                    "audio": row["audio"]["bytes"],
                    "duration_seconds": row["num_samples"] / 16_000,
                }
            )
    report = {
        "dataset": {
            "name": "google/fleurs",
            "license": "CC-BY-4.0",
            "source": "https://huggingface.co/datasets/google/fleurs",
            "split": "validation",
            "samples_per_language": limit,
            "languages": list(LANGUAGES.values()),
            "provenance": provenance,
        },
        "hardware": f"{platform.system()}-{platform.machine()}",
        "runtime": {"python": platform.python_version()},
        "results": {},
        "limitations": [
            "FLEURS is general-domain read speech, not appliance-service dialogue.",
            "Hinglish and intent accuracy are not represented by this corpus.",
            "Noise and code-switching require a separately labeled corpus.",
        ],
    }
    for model in MODELS:
        started = time.perf_counter()
        rows = []
        for sample in samples:
            result = transcribe_audio(
                sample["audio"], language=sample["language"], model_name=model
            )
            wer, cer = error_rates(sample["reference"], result.transcript)
            audio_seconds = max(0.001, sample["duration_seconds"])
            rows.append(
                {
                    "id": sample["id"],
                    "language": sample["language"],
                    "wer": wer,
                    "cer": cer,
                    "latency_ms": result.latency_ms,
                    "real_time_factor": (result.latency_ms / 1000) / audio_seconds,
                    "reference": sample["reference"],
                    "hypothesis": result.transcript,
                }
            )
        total_audio_seconds = sum(max(0.001, s["duration_seconds"]) for s in samples)
        report["results"][model] = {
            "model": model,
            "samples": len(rows),
            "mean_wer": sum(row["wer"] for row in rows) / len(rows),
            "mean_cer": sum(row["cer"] for row in rows) / len(rows),
            "mean_latency_ms": sum(row["latency_ms"] for row in rows) / len(rows),
            "real_time_factor": sum(row["latency_ms"] for row in rows) / 1000 / total_audio_seconds,
            "language_metrics": {
                language: {
                    "samples": sum(row["language"] == language for row in rows),
                    "mean_wer": sum(row["wer"] for row in rows if row["language"] == language)
                    / sum(row["language"] == language for row in rows),
                    "mean_cer": sum(row["cer"] for row in rows if row["language"] == language)
                    / sum(row["language"] == language for row in rows),
                }
                for language in LANGUAGES.values()
            },
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "sample_rows": rows,
        }
    output = Path("docs/evidence/voice-benchmark-8b.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

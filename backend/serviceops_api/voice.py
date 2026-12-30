"""Explicit voice adapters. Local Whisper is optional; fallback is never called inference."""

from __future__ import annotations

import io
import time
from dataclasses import dataclass

from serviceops_api.config import settings


class VoiceInputError(ValueError):
    pass


@dataclass(frozen=True)
class TranscriptionResult:
    transcript: str
    language: str
    mode: str
    model: str
    latency_ms: float
    warning: str | None = None


def _wav_duration_seconds(content: bytes) -> float | None:
    if not content.startswith(b"RIFF") or content[8:12] != b"WAVE":
        return None
    try:
        import wave

        with wave.open(io.BytesIO(content)) as handle:
            frames = handle.getnframes()
            rate = handle.getframerate()
            return frames / rate if rate else None
    except (EOFError, wave.Error):
        return None


def _decode_audio(content: bytes) -> object:
    """Decode to a 16 kHz mono numpy array without relying on faster-whisper's PyAV call."""
    import numpy as np

    if content.startswith(b"RIFF"):
        import wave

        with wave.open(io.BytesIO(content), "rb") as handle:
            rate = handle.getframerate()
            channels = handle.getnchannels()
            samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16)
        samples = samples.reshape(-1, channels).mean(axis=1) if channels > 1 else samples
        values = samples.astype(np.float32) / 32768.0
        if rate != 16_000 and len(values):
            target = max(1, round(len(values) * 16_000 / rate))
            values = np.interp(
                np.linspace(0, len(values) - 1, target), np.arange(len(values)), values
            ).astype(np.float32)
        return values
    import av

    container = av.open(io.BytesIO(content), mode="r")
    resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16_000)
    frames = []
    for frame in container.decode(audio=0):
        for converted in resampler.resample(frame):
            frames.append(converted.to_ndarray().reshape(-1))
    if not frames:
        raise VoiceInputError("Audio contains no decodable samples")
    return np.concatenate(frames).astype(np.float32) / 32768.0


def validate_audio(*, content: bytes, media_type: str | None) -> float | None:
    if len(content) > settings.voice_max_audio_bytes:
        raise VoiceInputError("Audio exceeds the configured size limit")
    if media_type and media_type not in settings.voice_allowed_audio_types:
        raise VoiceInputError("Unsupported audio type")
    duration = _wav_duration_seconds(content)
    if duration is not None and duration > settings.voice_max_duration_seconds:
        raise VoiceInputError("Audio exceeds the configured duration limit")
    return duration


def transcribe_audio(
    content: bytes,
    *,
    media_type: str | None = None,
    language: str = "auto",
    fallback_text: str | None = None,
) -> TranscriptionResult:
    started = time.perf_counter()
    validate_audio(content=content, media_type=media_type)
    if settings.voice_stt_mode == "local_whisper":
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "VOICE_STT_MODE=local_whisper requires the optional faster-whisper package"
            ) from exc
        model = WhisperModel(settings.voice_whisper_model, device="auto", compute_type="int8")
        segments, info = model.transcribe(
            _decode_audio(content), language=None if language == "auto" else language
        )
        transcript = " ".join(segment.text.strip() for segment in segments).strip()
        detected = getattr(info, "language", None) or language
        return TranscriptionResult(
            transcript=transcript,
            language=detected,
            mode="local_whisper",
            model=settings.voice_whisper_model,
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
    if not fallback_text or not fallback_text.strip():
        return TranscriptionResult(
            transcript="",
            language=language if language != "auto" else "unknown",
            mode="deterministic_text_fallback",
            model="none",
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
            warning="No local speech model is enabled; provide text fallback for deterministic testing.",
        )
    return TranscriptionResult(
        transcript=fallback_text.strip(),
        language=language if language != "auto" else "undetermined",
        mode="deterministic_text_fallback",
        model="none",
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        warning="This transcript came from explicit test text, not audio inference.",
    )


def text_to_speech_adapter(text: str, *, language: str = "en") -> dict[str, str]:
    """Return a browser-TTS contract; server audio is not fabricated or retained."""
    return {
        "mode": "browser_speech_synthesis",
        "language": language,
        "text": text,
        "status": "client_adapter",
    }

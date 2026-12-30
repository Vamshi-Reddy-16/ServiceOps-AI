"""Explicit voice adapters. Local Whisper is optional; fallback is never called inference."""

from __future__ import annotations

import io
import math
import platform
import subprocess
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache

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


@lru_cache(maxsize=3)
def _whisper_model(model_name: str):
    from faster_whisper import WhisperModel

    return WhisperModel(model_name, device="auto", compute_type="int8")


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

        try:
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
        except wave.Error:
            pass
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


def audio_activity(content: bytes, *, media_type: str | None = None) -> dict[str, float | bool]:
    """Small local energy VAD used only for turn boundaries, not speech recognition."""
    validate_audio(content=content, media_type=media_type)
    # Keep the VAD available in the base API install. Transformer transcription
    # may use NumPy, but an absent optional voice dependency must not disable
    # silence detection or the deterministic fallback.
    if content.startswith(b"RIFF"):
        import wave
        from array import array

        try:
            with wave.open(io.BytesIO(content), "rb") as handle:
                raw = handle.readframes(handle.getnframes())
                channels = handle.getnchannels()
                sample_width = handle.getsampwidth()
            if sample_width == 2:
                values = array("h")
                values.frombytes(raw)
                if values and channels > 1:
                    values = array("h", values[::channels])
                rms = (
                    math.sqrt(sum(value * value for value in values) / len(values)) / 32768.0
                    if values
                    else 0.0
                )
            else:
                rms = 0.0
        except (EOFError, wave.Error):
            rms = 0.0
    else:
        rms = 0.0
    return {"rms": round(rms, 6), "speech_present": rms >= settings.voice_vad_rms_threshold}


def transcribe_audio(
    content: bytes,
    *,
    media_type: str | None = None,
    language: str = "auto",
    fallback_text: str | None = None,
    model_name: str | None = None,
) -> TranscriptionResult:
    started = time.perf_counter()
    validate_audio(content=content, media_type=media_type)
    if settings.voice_stt_mode == "local_whisper" or model_name:
        try:
            effective_model = model_name or settings.voice_whisper_model
            model = _whisper_model(effective_model)
        except ImportError as exc:
            raise RuntimeError(
                "VOICE_STT_MODE=local_whisper requires the optional faster-whisper package"
            ) from exc
        segments, info = model.transcribe(
            _decode_audio(content), language=None if language == "auto" else language
        )
        transcript = " ".join(segment.text.strip() for segment in segments).strip()
        detected = getattr(info, "language", None) or language
        return TranscriptionResult(
            transcript=transcript,
            language=detected,
            mode="local_whisper",
            model=effective_model,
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


def _say_voice(language: str) -> str:
    return {"en": "Aman", "hi": "Lekha", "hinglish": "Aman", "te": "Geeta"}.get(language, "Aman")


def synthesize_local_audio(text: str, *, language: str = "en") -> tuple[bytes, str] | None:
    """Generate an ephemeral local AIFF with macOS say; return None off macOS."""
    if platform.system() != "Darwin":
        return None
    with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as handle:
        path = handle.name
    try:
        subprocess.run(
            ["say", "-v", _say_voice(language), "-o", path, text],
            check=True,
            capture_output=True,
            timeout=30,
        )
        with open(path, "rb") as handle:
            return handle.read(), "audio/aiff"
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            import os

            os.unlink(path)
        except OSError:
            pass


def text_to_speech_adapter(text: str, *, language: str = "en") -> dict[str, str]:
    """Return a local server-TTS contract with browser fallback metadata."""
    local = synthesize_local_audio(text, language=language)
    return {
        "mode": "local_macos_say" if local else "browser_speech_synthesis",
        "language": language,
        "text": text,
        "status": "audio_generated" if local else "client_adapter",
        "fallback": "browser_speech_synthesis",
    }

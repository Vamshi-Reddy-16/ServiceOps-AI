import io
import wave

from fastapi.testclient import TestClient

from serviceops_api.main import app
from serviceops_api.voice import (
    audio_activity,
    synthesize_local_audio,
    transcribe_audio,
    validate_audio,
)

client = TestClient(app)


def _wav_bytes(seconds: float = 0.1) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16_000)
        handle.writeframes(b"\x00\x00" * int(16_000 * seconds))
    return stream.getvalue()


def test_voice_capabilities_are_explicit_about_model_availability() -> None:
    response = client.get("/api/v1/voice/capabilities")
    assert response.status_code == 200
    payload = response.json()
    assert payload["supported_languages"] == ["en", "hi", "hinglish", "te"]
    assert payload["raw_audio_retained_by_default"] is False
    assert "speech_synthesis" in payload["tts"]


def test_deterministic_text_fallback_is_not_presented_as_audio_inference() -> None:
    content = _wav_bytes()
    assert validate_audio(content=content, media_type="audio/wav") is not None
    result = transcribe_audio(
        content, media_type="audio/wav", language="hi", fallback_text="कूलिंग ठीक नहीं है"
    )
    assert result.mode == "deterministic_text_fallback"
    assert result.transcript == "कूलिंग ठीक नहीं है"
    assert "not audio inference" in (result.warning or "")


def test_transcribe_endpoint_rejects_unsupported_audio_type() -> None:
    response = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("note.exe", b"synthetic", "application/octet-stream")},
        data={"language": "en"},
    )
    assert response.status_code == 422


def test_tts_endpoint_returns_browser_adapter_contract() -> None:
    response = client.post("/api/v1/voice/tts", data={"text": "Hello", "language": "en"})
    assert response.status_code == 200
    assert response.json()["mode"] in {"local_macos_say", "browser_speech_synthesis"}


def test_local_vad_marks_silence_as_no_speech() -> None:
    activity = audio_activity(_wav_bytes(), media_type="audio/wav")
    assert activity["speech_present"] is False
    assert activity["rms"] == 0.0


def test_local_tts_generates_audio_when_macos_voice_engine_is_available() -> None:
    audio = synthesize_local_audio("Appointment confirmed", language="en")
    if audio is not None:
        assert audio[0].startswith(b"FORM")
        assert audio[1] == "audio/aiff"

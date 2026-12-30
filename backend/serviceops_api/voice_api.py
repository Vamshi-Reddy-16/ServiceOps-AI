from __future__ import annotations

import json
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select
from starlette.responses import Response

from serviceops_api.config import settings
from serviceops_api.db.models import UserSession
from serviceops_api.db.mongo import get_workflow_state, save_workflow_state
from serviceops_api.db.session import SessionLocal
from serviceops_api.security import digest
from serviceops_api.voice import (
    VoiceInputError,
    audio_activity,
    synthesize_local_audio,
    text_to_speech_adapter,
    transcribe_audio,
)
from serviceops_api.workflow.simulation import append_response

router = APIRouter(prefix="/api/v1/voice", tags=["voice"])


class VoiceTurn(BaseModel):
    run_id: str = Field(min_length=1)
    text: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="auto", pattern="^(auto|en|hi|hinglish|te)$")


@router.get("/capabilities")
def capabilities() -> dict[str, object]:
    whisper_available = False
    try:
        import faster_whisper  # noqa: F401

        whisper_available = True
    except ImportError:
        pass
    return {
        "stt_mode": settings.voice_stt_mode,
        "whisper_available": whisper_available,
        "configured_model": settings.voice_whisper_model,
        "supported_languages": ["en", "hi", "hinglish", "te"],
        "tts": "local_macos_say+browser_speech_synthesis"
        if platform.system() == "Darwin"
        else "browser_speech_synthesis",
        "raw_audio_retained_by_default": False,
        "max_audio_bytes": settings.voice_max_audio_bytes,
        "max_duration_seconds": settings.voice_max_duration_seconds,
        "binary_websocket": True,
        "vad": "local_rms",
        "sequence_deduplication": True,
        "session_max_seconds": settings.voice_session_max_seconds,
    }


@router.get("/benchmark")
def benchmark() -> dict[str, object]:
    path = Path("docs/evidence/voice-benchmark-8b.json")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Voice benchmark has not been generated")
    return json.loads(path.read_text())


@router.post("/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
    language: str = Form(default="auto"),
    fallback_text: str | None = Form(default=None),
) -> dict[str, object]:
    if language not in {"auto", "en", "hi", "hinglish", "te"}:
        raise HTTPException(status_code=422, detail="Unsupported language selection")
    content = await audio.read(settings.voice_max_audio_bytes + 1)
    try:
        result = transcribe_audio(
            content,
            media_type=audio.content_type,
            language=language,
            fallback_text=fallback_text,
        )
    except VoiceInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return result.__dict__


@router.post("/tts")
def tts(text: str = Form(..., min_length=1, max_length=4000), language: str = Form("en")):
    return text_to_speech_adapter(text, language=language)


@router.post("/tts/audio")
def tts_audio(text: str = Form(..., min_length=1, max_length=4000), language: str = Form("en")):
    audio = synthesize_local_audio(text, language=language)
    if audio is None:
        raise HTTPException(status_code=503, detail="Local server-side TTS is unavailable")
    content, media_type = audio
    return Response(
        content=content, media_type=media_type, headers={"X-Audio-Retention": "not-retained"}
    )


@router.post("/turn")
def voice_turn(payload: VoiceTurn) -> dict[str, object]:
    state = get_workflow_state(payload.run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="voice workflow run not found")
    updated = append_response(state, payload.text)
    updated.setdefault("execution_history", []).append(
        {
            "node": "voice_gateway",
            "outcome": "text_turn",
            "metadata": {"language": payload.language},
        }
    )
    save_workflow_state(updated)
    return updated


@router.websocket("/ws/{run_id}")
async def voice_socket(websocket: WebSocket, run_id: str) -> None:
    if settings.security_enforced:
        raw_token = websocket.cookies.get(settings.session_cookie_name)
        with SessionLocal() as db:
            session = db.scalar(
                select(UserSession).where(
                    UserSession.token_hash == digest(raw_token or ""),
                    UserSession.revoked_at.is_(None),
                )
            )
            if session is None:
                await websocket.close(code=4401, reason="authentication required")
                return
    state = get_workflow_state(run_id)
    if state is None:
        await websocket.close(code=4404, reason="workflow run not found")
        return
    await websocket.accept()
    connected_at = time.monotonic()
    session_id = f"voice-{uuid4().hex}"
    pending_sequence: int | None = None
    pending_language = "auto"
    audio_buffer = bytearray()
    try:
        await websocket.send_json(
            {"type": "ready", "session_id": session_id, "mode": "text_fallback", "run_id": run_id}
        )
        while time.monotonic() - connected_at < settings.voice_session_max_seconds:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if message.get("bytes") is not None:
                if pending_sequence is None:
                    await websocket.send_json({"type": "error", "code": "sequence_header_required"})
                    continue
                audio_buffer.extend(message["bytes"])
                if len(audio_buffer) > settings.voice_stream_buffer_bytes:
                    audio_buffer.clear()
                    pending_sequence = None
                    await websocket.send_json({"type": "error", "code": "audio_backpressure"})
                    continue
                await websocket.send_json(
                    {
                        "type": "audio_buffered",
                        "sequence": pending_sequence,
                        "bytes": len(audio_buffer),
                    }
                )
                continue
            raw = message.get("text")
            if not raw:
                continue
            try:
                payload = json.loads(raw)
                if payload.get("type") == "audio_chunk":
                    sequence = int(payload.get("sequence", -1))
                    seen = state.setdefault("voice_sequences", [])
                    if sequence in seen or sequence == pending_sequence:
                        await websocket.send_json({"type": "duplicate", "sequence": sequence})
                    else:
                        pending_sequence = sequence
                        pending_language = str(payload.get("language", "auto"))
                        await websocket.send_json({"type": "audio_ready", "sequence": sequence})
                    continue
                if payload.get("type") == "audio_commit":
                    sequence = int(payload.get("sequence", -1))
                    if pending_sequence != sequence:
                        await websocket.send_json({"type": "error", "code": "sequence_mismatch"})
                        continue
                    if not audio_buffer:
                        await websocket.send_json({"type": "error", "code": "empty_audio"})
                        pending_sequence = None
                        continue
                    activity = audio_activity(bytes(audio_buffer))
                    if not activity["speech_present"]:
                        state["voice_sequences"] = [*state.get("voice_sequences", []), sequence][
                            -100:
                        ]
                        save_workflow_state(state)
                        await websocket.send_json(
                            {"type": "vad_end", "sequence": sequence, "activity": activity}
                        )
                    elif settings.voice_stt_mode != "local_whisper":
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": "local_whisper_disabled",
                                "message": "Set VOICE_STT_MODE=local_whisper for binary transcription.",
                            }
                        )
                    else:
                        result = transcribe_audio(bytes(audio_buffer), language=pending_language)
                        transcript = result.transcript
                        state["voice_sequences"] = [*state.get("voice_sequences", []), sequence][
                            -100:
                        ]
                        if transcript:
                            state = append_response(state, transcript)
                        state.setdefault("execution_history", []).append(
                            {
                                "node": "voice_gateway",
                                "outcome": "binary_audio_transcribed",
                                "metadata": {
                                    "sequence": sequence,
                                    "latency_ms": result.latency_ms,
                                    "language": result.language,
                                },
                            }
                        )
                        save_workflow_state(state)
                        await websocket.send_json(
                            {
                                "type": "transcript",
                                "sequence": sequence,
                                "transcript": transcript,
                                "latency_ms": result.latency_ms,
                                "state": state,
                            }
                        )
                    audio_buffer.clear()
                    pending_sequence = None
                    continue
                if payload.get("type") == "interrupt":
                    await websocket.send_json({"type": "interrupted", "run_id": run_id})
                    continue
                if payload.get("type") == "cancel":
                    await websocket.send_json({"type": "cancelled", "run_id": run_id})
                    break
                if payload.get("type") != "text" or not str(payload.get("text", "")).strip():
                    await websocket.send_json({"type": "error", "code": "invalid_turn"})
                    continue
                state = append_response(state, str(payload["text"]))
                state.setdefault("execution_history", []).append(
                    {"node": "voice_gateway", "outcome": "websocket_text_turn", "metadata": {}}
                )
                save_workflow_state(state)
                await websocket.send_json({"type": "state", "state": state})
            except (ValueError, KeyError, TypeError):
                await websocket.send_json({"type": "error", "code": "invalid_json"})
    except WebSocketDisconnect:
        return
    finally:
        state.setdefault("execution_history", []).append(
            {
                "node": "voice_gateway",
                "outcome": "session_closed",
                "metadata": {"session_id": session_id, "closed_at": datetime.now(UTC).isoformat()},
            }
        )
        save_workflow_state(state)

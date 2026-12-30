from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select

from serviceops_api.config import settings
from serviceops_api.db.models import UserSession
from serviceops_api.db.mongo import get_workflow_state, save_workflow_state
from serviceops_api.db.session import SessionLocal
from serviceops_api.security import digest
from serviceops_api.voice import VoiceInputError, text_to_speech_adapter, transcribe_audio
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
        "tts": "browser_speech_synthesis",
        "raw_audio_retained_by_default": False,
        "max_audio_bytes": settings.voice_max_audio_bytes,
        "max_duration_seconds": settings.voice_max_duration_seconds,
    }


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
    try:
        await websocket.send_json(
            {"type": "ready", "session_id": session_id, "mode": "text_fallback", "run_id": run_id}
        )
        while time.monotonic() - connected_at < settings.voice_session_max_seconds:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if message.get("bytes") is not None:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "audio_stream_requires_local_adapter",
                        "message": "Binary audio streaming is unavailable in this deterministic session.",
                    }
                )
                continue
            raw = message.get("text")
            if not raw:
                continue
            try:
                payload = json.loads(raw)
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

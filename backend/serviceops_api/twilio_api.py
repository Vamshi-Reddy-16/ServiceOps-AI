from __future__ import annotations

import base64
import hashlib
import hmac
import re
from datetime import date
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from starlette.responses import Response

from serviceops_api.config import settings
from serviceops_api.db.mongo import (
    find_telephony_calls,
    get_workflow_state,
    record_telephony_call,
    save_workflow_state,
)
from serviceops_api.db.session import SessionLocal
from serviceops_api.security import current_user, require_csrf
from serviceops_api.workflow.simulation import append_response, start_interaction

router = APIRouter(prefix="/api/v1/twilio", tags=["twilio"])
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
TWILIO_SID = re.compile(r"^AC[0-9a-fA-F]{32}$")
TWILIO_API_HOST = "api.twilio.com"


class OutboundCallRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=80)
    visit_id: str = Field(min_length=1, max_length=80)
    service_date: date
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")
    test_number: str | None = None
    consent: bool = False
    run_id: str | None = None

    @field_validator("test_number")
    @classmethod
    def valid_test_number(cls, value: str | None) -> str | None:
        if value is not None and not E164.fullmatch(value):
            raise ValueError("test_number must be an E.164 number")
        return value


def _configured() -> bool:
    return bool(
        settings.twilio_enabled
        and settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
        and settings.twilio_webhook_base_url
    )


def _test_number_allowed(number: str) -> bool:
    return E164.fullmatch(number) is not None and number in settings.twilio_test_numbers


def _twilio_endpoint(account_sid: str) -> str:
    if not TWILIO_SID.fullmatch(account_sid):
        raise ValueError("TWILIO_ACCOUNT_SID must be a valid Twilio AC SID")
    endpoint = f"https://{TWILIO_API_HOST}/2010-04-01/Accounts/{account_sid}/Calls.json"
    if not endpoint.startswith(f"https://{TWILIO_API_HOST}/"):
        raise ValueError("Twilio endpoint must use the pinned HTTPS host")
    return endpoint


def _twiml(action_url: str, language: str) -> str:
    prompt = (
        "कल की विज़िट की पुष्टि के लिए 1 दबाएँ, रद्द करने के लिए 2, या समय बदलने के लिए 3 दबाएँ।"
        if language == "hi"
        else "Press 1 to confirm tomorrow's visit, 2 to cancel, or 3 to reschedule."
    )
    return f'<Response><Gather numDigits="1" action="{action_url}" method="POST"><Say>{prompt}</Say></Gather></Response>'


def _signature_valid(request_url: str, params: dict[str, str], signature: str | None) -> bool:
    if not settings.twilio_auth_token or not signature:
        return False
    payload = request_url + "".join(f"{key}{params[key]}" for key in sorted(params))
    expected = base64.b64encode(
        hmac.new(settings.twilio_auth_token.encode(), payload.encode(), hashlib.sha1).digest()
    ).decode()
    return hmac.compare_digest(expected, signature)


@router.get("/status")
def status() -> dict[str, object]:
    return {
        "provider": "twilio",
        "enabled": _configured(),
        "mode": "twilio" if _configured() else "deterministic",
        "webhook_validation": bool(settings.twilio_verify_webhook),
        "message": "Outbound calls require explicit consent and configured verified test credentials."
        if _configured()
        else "Twilio is not configured; no telephone call can be placed.",
    }


@router.post("/calls")
def create_call(payload: OutboundCallRequest, request: Request) -> dict[str, object]:
    with SessionLocal() as db:
        actor = current_user(request, db)
        require_csrf(request, db, actor)
    run_id = payload.run_id or str(uuid4())
    start_interaction(
        customer_id=payload.customer_id,
        visit_id=payload.visit_id,
        service_date=payload.service_date,
        preferred_language=payload.preferred_language,
        responses=[],
        run_id=run_id,
    )
    number = payload.test_number
    if not _configured() or not payload.consent or not number or not _test_number_allowed(number):
        record_telephony_call(
            run_id=run_id,
            customer_id=payload.customer_id,
            visit_id=payload.visit_id,
            provider="deterministic",
            status="simulated",
            reason="Twilio is unavailable, consent was not supplied, or no verified test number was provided.",
        )
        return {
            "run_id": run_id,
            "status": "simulated",
            "provider": "deterministic",
            "placed": False,
        }
    action = f"{settings.twilio_webhook_base_url.rstrip('/')}/api/v1/twilio/webhook/voice?run_id={run_id}"
    twiml = _twiml(action, payload.preferred_language)
    body = urlencode({"To": number, "From": settings.twilio_from_number, "Twiml": twiml}).encode()
    try:
        url = _twilio_endpoint(settings.twilio_account_sid or "")
        with httpx.Client(follow_redirects=False, timeout=15.0) as client:
            response = client.post(
                url,
                content=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                auth=(settings.twilio_account_sid or "", settings.twilio_auth_token or ""),
            )
            response.raise_for_status()
            result = response.text
        record_telephony_call(
            run_id=run_id,
            customer_id=payload.customer_id,
            visit_id=payload.visit_id,
            provider="twilio",
            status="queued",
            reason="Twilio accepted the outbound request.",
        )
        return {
            "run_id": run_id,
            "status": "queued",
            "provider": "twilio",
            "placed": True,
            "provider_response": result[:200],
        }
    except Exception as exc:
        record_telephony_call(
            run_id=run_id,
            customer_id=payload.customer_id,
            visit_id=payload.visit_id,
            provider="twilio",
            status="failed",
            reason=f"Provider request failed: {type(exc).__name__}",
        )
        raise HTTPException(status_code=502, detail="Twilio call could not be placed") from exc


@router.get("/calls")
def calls(
    limit: int = Query(default=50, ge=1, le=200), _: object = None
) -> list[dict[str, object]]:
    return find_telephony_calls(limit=limit)


@router.post("/webhook/voice")
async def voice_webhook(request: Request, run_id: str = Query(..., min_length=1)) -> Response:
    form = await request.form()
    params = {str(key): str(value) for key, value in form.items()}
    if settings.twilio_verify_webhook and not _signature_valid(
        str(request.url), params, request.headers.get("X-Twilio-Signature")
    ):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")
    digit = params.get("Digits", "")
    state = get_workflow_state(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="workflow run not found")
    if digit not in {"1", "2", "3"}:
        updated = append_response(state, digit or None)
    else:
        updated = append_response(state, digit)
    save_workflow_state(updated)
    record_telephony_call(
        run_id=run_id,
        customer_id=updated["customer_id"],
        visit_id=updated["visit_id"],
        provider="twilio",
        status="response",
        reason=f"Received IVR key {digit or 'unanswered'}.",
    )
    return Response(
        content="<Response><Say>Thank you. Your response has been recorded.</Say></Response>",
        media_type="application/xml",
    )

"""Bounded, explicit job handlers used by the worker process."""

import base64
import time
from datetime import date

from serviceops_api.db.session import SessionLocal
from serviceops_api.jobs import update_progress


def optimization(payload: dict, job_id: str) -> dict:
    from serviceops_api.api import _optimization_inputs
    from serviceops_api.optimization import OptimizationWeights, optimize_schedule

    with SessionLocal() as db:
        jobs, slots = _optimization_inputs(db, date.fromisoformat(payload["service_date"]))
    update_progress(job_id, 25)
    result = optimize_schedule(
        jobs,
        slots,
        OptimizationWeights(**payload.get("weights", {})),
        time_limit_seconds=payload.get("time_limit_seconds", 5.0),
    )
    update_progress(job_id, 90, result["metrics"])
    return result


def document_index(payload: dict, job_id: str) -> dict:
    update_progress(job_id, 50)
    return {
        "document_id": payload.get("document_id"),
        "status": "indexing delegated to transactional ingestion",
    }


def transcription(payload: dict, job_id: str) -> dict:
    from serviceops_api.voice import transcribe_audio

    audio = base64.b64decode(payload["audio_base64"])
    result = transcribe_audio(
        audio,
        media_type=payload.get("media_type"),
        language=payload.get("language", "auto"),
        fallback_text=payload.get("fallback_text"),
    )
    return result.__dict__


def ai_evaluation(payload: dict, job_id: str) -> dict:
    from serviceops_api.evaluation import run_deterministic_evaluation

    update_progress(job_id, 50)
    time.sleep(min(float(payload.get("sleep_seconds", 0)), 10.0))
    if payload.get("mode", "deterministic") != "deterministic":
        raise ValueError(
            "live evaluation is opt-in and must be executed by an authorized bounded runner"
        )
    result = run_deterministic_evaluation()
    update_progress(job_id, 90, result["metrics"])
    return result


def full_day_simulation(payload: dict, job_id: str) -> dict:
    from serviceops_api.workflow.simulation import run_full_day

    results = run_full_day(date.fromisoformat(payload["service_date"]))
    return {"count": len(results), "run_ids": [state["run_id"] for state in results]}


HANDLERS = {
    "optimization": optimization,
    "document_index": document_index,
    "transcription": transcription,
    "ai_evaluation": ai_evaluation,
    "full_day_simulation": full_day_simulation,
}

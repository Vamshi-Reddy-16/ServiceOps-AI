"""Retryable PostgreSQL-to-Mongo synchronization for workflow artifacts."""

from datetime import UTC, datetime

from sqlalchemy import select

from serviceops_api.db.models import OutboxEvent
from serviceops_api.db.mongo import save_workflow_state
from serviceops_api.db.session import SessionLocal


def process_outbox_once(limit: int = 20) -> int:
    processed = 0
    with SessionLocal.begin() as db:
        events = list(
            db.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.status == "pending")
                .order_by(OutboxEvent.created_at)
                .with_for_update(skip_locked=True)
                .limit(limit)
            )
        )
        for event in events:
            try:
                if event.event_type == "workflow_checkpoint":
                    save_workflow_state(event.payload)
                event.status = "processed"
                event.processed_at = datetime.now(UTC)
                event.attempts += 1
                processed += 1
            except Exception as exc:  # noqa: BLE001 - retain the event for retry/dead-letter review
                event.attempts += 1
                event.last_error = f"{type(exc).__name__}: {exc}"[:2000]
                if event.attempts >= 10:
                    event.status = "dead_letter"
    return processed

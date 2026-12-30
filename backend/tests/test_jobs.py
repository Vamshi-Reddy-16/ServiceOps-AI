from uuid import uuid4

from sqlalchemy import select

from serviceops_api.db.models import BackgroundJob, OutboxEvent, WorkflowCheckpoint
from serviceops_api.db.session import SessionLocal
from serviceops_api.jobs import add_outbox_event, checkpoint_workflow, enqueue_job, worker_loop
from serviceops_api.outbox import process_outbox_once


def test_job_enqueue_is_idempotent_and_worker_recovers_state():
    key = f"pytest-job-{uuid4().hex}"
    first = enqueue_job(
        job_type="ai_evaluation",
        payload={"mode": "deterministic"},
        idempotency_key=key,
    )
    second = enqueue_job(
        job_type="ai_evaluation",
        payload={"mode": "deterministic"},
        idempotency_key=key,
    )
    assert first.id == second.id
    worker_loop(worker_id="pytest-worker", once=True)
    with SessionLocal() as db:
        job = db.get(BackgroundJob, first.id)
        assert job is not None
        assert job.status == "succeeded"
        assert job.progress == 100


def test_checkpoint_and_outbox_processing_are_repeatable():
    run_id = f"pytest-run-{uuid4().hex}"
    event_key = f"pytest-event-{uuid4().hex}"
    state = {"run_id": run_id, "current_node": "test", "customer_id": "synthetic"}
    checkpoint_workflow(run_id, 1, "test", state, "pytest-correlation")
    add_outbox_event(
        event_key=event_key,
        event_type="workflow_checkpoint",
        aggregate_id=run_id,
        payload=state,
    )
    process_outbox_once(1000)
    process_outbox_once(1000)
    with SessionLocal() as db:
        assert db.scalar(select(WorkflowCheckpoint.id).where(WorkflowCheckpoint.run_id == run_id))
        assert (
            db.scalar(select(OutboxEvent.status).where(OutboxEvent.event_key == event_key))
            == "processed"
        )

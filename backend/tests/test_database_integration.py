from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

import serviceops_api.db.mongo as mongo_module
from serviceops_api.db.models import (
    CallResponse,
    Customer,
    FinalScheduleAllocation,
    RepairVisit,
    TechnicianTimeSlot,
    WaitingListEntry,
)
from serviceops_api.db.mongo import (
    find_human_escalations,
    record_call_transcript,
    record_decision_log,
    record_human_escalation,
)
from serviceops_api.db.session import SessionLocal, mongo_database, mongodb_ready, postgres_ready
from serviceops_api.main import app
from serviceops_api.seed import seed
from serviceops_api.services import SchedulingConflictError, allocate_visit, cancel_visit

pytestmark = pytest.mark.integration
TEST_DATE = date(2026, 12, 31)


def test_real_databases_are_ready_and_seed_counts_are_exact() -> None:
    assert postgres_ready() is True
    assert mongodb_ready() is True
    service_date = TEST_DATE
    seed(service_date)
    seed(service_date)
    with SessionLocal() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(RepairVisit)
                .where(RepairVisit.service_date == service_date)
            )
            == 10
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(TechnicianTimeSlot)
                .where(TechnicianTimeSlot.service_date == service_date)
            )
            == 12
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(WaitingListEntry)
                .where(WaitingListEntry.service_date == service_date)
            )
            == 4
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(FinalScheduleAllocation)
                .join(RepairVisit, FinalScheduleAllocation.visit_id == RepairVisit.id)
                .where(RepairVisit.service_date == service_date)
                .where(FinalScheduleAllocation.status == "active")
            )
            == 10
        )


def test_seed_is_idempotent_and_call_history_keeps_invalid_and_unanswered() -> None:
    service_date = TEST_DATE
    seed(service_date)
    with SessionLocal() as db:
        responses = db.scalars(
            select(CallResponse).where(CallResponse.id.like("call-fixture-20261231-%"))
        ).all()
        assert {response.outcome for response in responses} >= {
            "confirmed",
            "invalid",
            "unanswered",
        }
        assert (
            db.scalar(
                select(func.count()).select_from(Customer).where(Customer.id.like("sim-20261231-%"))
            )
            == 14
        )


def test_database_constraint_and_concurrent_allocation_allow_only_one_winner() -> None:
    suffix = uuid4().hex[:8]
    with SessionLocal.begin() as db:
        db.add_all(
            [
                Customer(
                    id=f"test-cust-a-{suffix}",
                    full_name="Synthetic Test A",
                    phone=f"mock-test-a-{suffix}",
                    address="Test address",
                    landmark="Test landmark",
                ),
                Customer(
                    id=f"test-cust-b-{suffix}",
                    full_name="Synthetic Test B",
                    phone=f"mock-test-b-{suffix}",
                    address="Test address",
                    landmark="Test landmark",
                ),
                RepairVisit(
                    id=f"test-visit-a-{suffix}",
                    customer_id=f"test-cust-a-{suffix}",
                    service_date=TEST_DATE,
                    appliance_type="Refrigerator",
                    appliance_problem="Test",
                    preferred_language="en",
                ),
                RepairVisit(
                    id=f"test-visit-b-{suffix}",
                    customer_id=f"test-cust-b-{suffix}",
                    service_date=TEST_DATE,
                    appliance_type="Refrigerator",
                    appliance_problem="Test",
                    preferred_language="en",
                ),
            ]
        )
    barrier = Barrier(2)

    def attempt(visit_id: str) -> str:
        with SessionLocal() as db:
            barrier.wait()
            try:
                allocate_visit(db, visit_id=visit_id, slot_id="sim-20261231-slot-03-03")
                db.commit()
                return "won"
            except SchedulingConflictError:
                db.rollback()
                return "lost"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(attempt, [f"test-visit-a-{suffix}", f"test-visit-b-{suffix}"]))
    assert sorted(outcomes) == ["lost", "won"]
    with SessionLocal.begin() as db:
        db.execute(
            delete(FinalScheduleAllocation).where(
                FinalScheduleAllocation.visit_id.like(f"test-visit-%-{suffix}")
            )
        )
        db.execute(delete(RepairVisit).where(RepairVisit.id.like(f"test-visit-%-{suffix}")))
        db.execute(delete(Customer).where(Customer.id.like(f"test-cust-%-{suffix}")))


def test_cancellation_releases_slot_and_preserves_allocation_history() -> None:
    with SessionLocal() as db:
        cancel_visit(db, visit_id="sim-20261231-visit-001", reason="integration-test")
        db.commit()
        active = db.scalar(
            select(FinalScheduleAllocation).where(
                FinalScheduleAllocation.visit_id == "sim-20261231-visit-001",
                FinalScheduleAllocation.status == "active",
            )
        )
        released = db.scalar(
            select(FinalScheduleAllocation).where(
                FinalScheduleAllocation.visit_id == "sim-20261231-visit-001",
                FinalScheduleAllocation.status == "released",
            )
        )
        assert active is None
        assert released is not None
        visit = db.get(RepairVisit, "sim-20261231-visit-001")
        assert visit is not None
        visit.status = "scheduled"
        allocate_visit(db, visit_id="sim-20261231-visit-001", slot_id="sim-20261231-slot-01-01")
        db.commit()


def test_mongodb_persists_transcript_and_human_escalation_query() -> None:
    run_id = f"integration-{uuid4().hex}"
    record_call_transcript(
        customer_id="cust-001",
        visit_id="visit-001",
        run_id=run_id,
        transcript=[{"speaker": "customer", "text": "Please help"}],
    )
    record_decision_log(
        customer_id="cust-001",
        visit_id="visit-001",
        run_id=run_id,
        decision="escalate",
        reason="unclear appliance issue",
    )
    record_human_escalation(
        customer_id="cust-001",
        visit_id="visit-001",
        run_id=run_id,
        reason="unclear appliance issue",
    )
    transcript = mongo_database.call_transcripts.find_one({"run_id": run_id})
    assert transcript is not None
    assert transcript["schema_version"] == 1
    escalations = find_human_escalations()
    assert any(item["run_id"] == run_id for item in escalations)
    for collection in [
        mongo_database.call_transcripts,
        mongo_database.agent_decision_logs,
        mongo_database.human_escalations,
    ]:
        collection.delete_many({"run_id": run_id})


def test_mongodb_failure_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> str:
        raise mongo_module.MongoPersistenceError("synthetic Mongo outage")

    monkeypatch.setattr(mongo_module, "_insert", fail)
    with pytest.raises(mongo_module.MongoPersistenceError, match="synthetic Mongo outage"):
        record_call_transcript(
            customer_id="cust-001", visit_id="visit-001", run_id="failure-test", transcript=[]
        )


def test_api_readiness_and_validation() -> None:
    with TestClient(app) as client:
        readiness = client.get("/api/v1/readiness")
        assert readiness.status_code == 200
        assert readiness.json() == {"ready": True, "postgres": True, "mongodb": True}
        invalid = client.post(
            "/api/v1/visits/sim-20261231-visit-001/call-responses", json={"response_key": ""}
        )
        assert invalid.status_code == 422

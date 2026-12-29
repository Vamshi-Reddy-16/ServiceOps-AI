from datetime import date
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from serviceops_api.db.models import (
    CallResponse,
    Customer,
    FinalScheduleAllocation,
    RepairVisit,
    TechnicianTimeSlot,
    WaitingListEntry,
)
from serviceops_api.db.mongo import mongo_database
from serviceops_api.db.session import SessionLocal, mongodb_ready, postgres_ready
from serviceops_api.main import app
from serviceops_api.seed import seed
from serviceops_api.workflow.graph import compiled_graph
from serviceops_api.workflow.simulation import run_full_day, start_interaction

pytestmark = pytest.mark.integration
SCENARIO_DATE = date(2027, 1, 1)
PREFIX = SCENARIO_DATE.strftime("%Y%m%d")


@pytest.fixture(scope="module", autouse=True)
def seed_scenario_date() -> None:
    assert postgres_ready() and mongodb_ready()
    with SessionLocal.begin() as db:
        db.execute(
            delete(FinalScheduleAllocation).where(
                FinalScheduleAllocation.visit_id.like(f"sim-{PREFIX}-%")
            )
        )
        db.execute(
            delete(FinalScheduleAllocation).where(
                FinalScheduleAllocation.visit_id.like(f"promoted-sim-{PREFIX}-%")
            )
        )
        db.execute(delete(CallResponse).where(CallResponse.visit_id.like(f"sim-{PREFIX}-%")))
        db.execute(
            delete(CallResponse).where(CallResponse.visit_id.like(f"promoted-sim-{PREFIX}-%"))
        )
        db.execute(delete(RepairVisit).where(RepairVisit.id.like(f"sim-{PREFIX}-%")))
        db.execute(delete(RepairVisit).where(RepairVisit.id.like(f"promoted-sim-{PREFIX}-%")))
        db.execute(delete(WaitingListEntry).where(WaitingListEntry.id.like(f"sim-{PREFIX}-%")))
        db.execute(delete(TechnicianTimeSlot).where(TechnicianTimeSlot.id.like(f"sim-{PREFIX}-%")))
        db.execute(delete(Customer).where(Customer.id.like(f"sim-{PREFIX}-%")))
    for collection in [
        mongo_database.call_transcripts,
        mongo_database.extracted_customer_details,
        mongo_database.agent_decision_logs,
        mongo_database.human_escalations,
        mongo_database.workflow_runs,
    ]:
        collection.delete_many({"visit_id": {"$regex": f"^sim-{PREFIX}-"}})
    seed(SCENARIO_DATE)


def identifiers(index: int) -> tuple[str, str]:
    return f"sim-{PREFIX}-cust-{index:03d}", f"sim-{PREFIX}-visit-{index:03d}"


def run_case(
    index: int,
    responses: list[str | None],
    *,
    waiting_acceptance: bool = False,
    language: str = "en",
):
    customer_id, visit_id = identifiers(index)
    return start_interaction(
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=SCENARIO_DATE,
        preferred_language=language,
        responses=responses,
        waiting_acceptance=waiting_acceptance,
    )


def test_compiled_graph_has_real_agent_nodes_and_conditional_execution() -> None:
    assert {
        "calling_agent",
        "detail_agent",
        "decision_agent",
        "human_handoff",
        "rag_agent",
    }.issubset(compiled_graph.nodes)
    state = run_case(1, ["1", "fridge problem, landmark Metro station, 11:00"])
    assert [item["node"] for item in state["execution_history"]] == [
        "calling_agent",
        "detail_agent",
        "decision_agent",
    ]
    assert state["decision"] == "confirmed"


def test_eight_assignment_scenarios_have_expected_routes_and_messages() -> None:
    cases = [
        (1, ["7", "7", "7"], "escalated_to_human", "human_handoff"),
        (2, [None, None], "escalated_to_human", "human_handoff"),
        (3, ["1", "I will not be home tomorrow"], "escalated_to_human", "human_handoff"),
        (
            4,
            ["3", "I may be available sometime after lunch"],
            "escalated_to_human",
            "human_handoff",
        ),
        (
            5,
            ["3", "fridge problem, landmark Metro station, 11:00"],
            "escalated_to_human",
            "human_handoff",
        ),
        (6, ["3", "There is a burning smell"], "escalated_to_human", "human_handoff"),
        (7, ["3", "How much will the repair cost?"], "escalated_to_human", "human_handoff"),
        (8, ["do not call"], "do_not_call", "calling_agent"),
    ]
    results = [run_case(index, responses) for index, responses, _, _ in cases]
    for result, (_, _, expected_decision, expected_node) in zip(results, cases, strict=True):
        assert result["decision"] == expected_decision
        assert result["execution_history"][-1]["node"] == expected_node
    assert "stop using the appliance" in results[5]["customer_message"]
    assert results[7]["do_not_call"] is True


def test_hindi_prompt_and_mixed_language_detail_are_supported() -> None:
    customer_id, visit_id = identifiers(9)
    waiting = start_interaction(
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=SCENARIO_DATE,
        preferred_language="hi",
        responses=[],
    )
    assert "कल की विज़िट" in waiting["customer_message"]
    result = run_case(
        9, ["3", "fridge ka cooling नहीं हो रहा, landmark Metro station, 15:00"], language="hi"
    )
    assert result["extracted_details"]["source_language"] == "mixed"


def test_cancellation_promotes_one_waiting_customer_atomically() -> None:
    before = None
    with SessionLocal() as db:
        before = db.scalar(
            select(func.count())
            .select_from(FinalScheduleAllocation)
            .where(FinalScheduleAllocation.status == "active")
        )
    result = run_case(10, ["2"], waiting_acceptance=True)
    assert result["decision"] == "cancelled"
    with SessionLocal() as db:
        promoted = db.scalar(
            select(func.count())
            .select_from(WaitingListEntry)
            .where(
                WaitingListEntry.service_date == SCENARIO_DATE,
                WaitingListEntry.status == "promoted",
            )
        )
        after = db.scalar(
            select(func.count())
            .select_from(FinalScheduleAllocation)
            .where(FinalScheduleAllocation.status == "active")
        )
        assert promoted == 1
        assert after == before


def test_valid_reschedule_releases_old_slot_and_allocates_new_slot() -> None:
    with SessionLocal() as db:
        active_slot = db.scalar(
            select(FinalScheduleAllocation.slot_id).where(
                FinalScheduleAllocation.visit_id == identifiers(9)[1],
                FinalScheduleAllocation.status == "active",
            )
        )
        available_slots = list(
            db.scalars(
                select(TechnicianTimeSlot)
                .where(TechnicianTimeSlot.service_date == SCENARIO_DATE)
                .order_by(TechnicianTimeSlot.starts_at)
            )
        )
        target_slot = next(
            slot
            for slot in available_slots
            if slot.id != active_slot
            and not db.scalar(
                select(FinalScheduleAllocation.id).where(
                    FinalScheduleAllocation.slot_id == slot.id,
                    FinalScheduleAllocation.status == "active",
                )
            )
        )
        requested_time = target_slot.starts_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime(
            "%H:%M"
        )
    result = run_case(9, ["3", f"fridge problem, landmark Metro station, {requested_time}"])
    assert result["decision"] == "rescheduled"
    with SessionLocal() as db:
        active = db.scalar(
            select(func.count())
            .select_from(FinalScheduleAllocation)
            .where(
                FinalScheduleAllocation.visit_id == identifiers(9)[1],
                FinalScheduleAllocation.status == "active",
            )
        )
        released = db.scalar(
            select(func.count())
            .select_from(FinalScheduleAllocation)
            .where(
                FinalScheduleAllocation.visit_id == identifiers(9)[1],
                FinalScheduleAllocation.status == "released",
            )
        )
        assert active == 1
        assert released >= 1


def test_duplicate_run_request_is_idempotent_for_call_response_and_allocation() -> None:
    run_id = f"duplicate-{uuid4().hex}"
    customer_id, visit_id = identifiers(1)
    first = start_interaction(
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=SCENARIO_DATE,
        preferred_language="en",
        responses=["1", "fridge problem, landmark Metro station, 11:00"],
        run_id=run_id,
    )
    second = start_interaction(
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=SCENARIO_DATE,
        preferred_language="en",
        responses=["1", "fridge problem, landmark Metro station, 11:00"],
        run_id=run_id,
    )
    assert first["decision"] == second["decision"] == "confirmed"
    with SessionLocal() as db:
        assert (
            db.scalar(
                select(func.count()).select_from(CallResponse).where(CallResponse.run_id == run_id)
            )
            == 2
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(FinalScheduleAllocation)
                .where(
                    FinalScheduleAllocation.visit_id == visit_id,
                    FinalScheduleAllocation.status == "active",
                )
            )
            == 1
        )


def test_full_day_simulation_returns_ten_correlated_runs() -> None:
    results = run_full_day(SCENARIO_DATE)
    assert len(results) == 10
    assert len({result["run_id"] for result in results}) == 10
    assert all(result["execution_history"] for result in results)
    assert (
        mongo_database.workflow_runs.count_documents(
            {"run_id": {"$in": [result["run_id"] for result in results]}}
        )
        == 10
    )


def test_simulation_api_start_submit_and_retrieve() -> None:
    customer_id, visit_id = identifiers(9)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/interactions",
            json={
                "customer_id": customer_id,
                "visit_id": visit_id,
                "service_date": SCENARIO_DATE.isoformat(),
                "preferred_language": "en",
            },
        )
        assert response.status_code == 201
        run_id = response.json()["run_id"]
        assert "Press 1" in response.json()["customer_message"]
        submitted = client.post(f"/api/v1/interactions/{run_id}/responses", json={"response": "1"})
        assert submitted.status_code == 200
        assert submitted.json()["decision"] is None
        submitted = client.post(
            f"/api/v1/interactions/{run_id}/responses",
            json={"response": "fridge problem, landmark Metro station, 11:00"},
        )
        assert submitted.status_code == 200
        assert submitted.json()["decision"] == "confirmed"
        retrieved = client.get(f"/api/v1/interactions/{run_id}")
        assert retrieved.status_code == 200
        assert retrieved.json()["run_id"] == run_id

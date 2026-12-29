from datetime import date

from sqlalchemy import select

from serviceops_api.config import settings
from serviceops_api.db.models import Customer, RepairVisit
from serviceops_api.db.mongo import get_workflow_state
from serviceops_api.db.session import SessionLocal
from serviceops_api.workflow.graph import GraphState, new_run_state, run_simulation


def start_interaction(
    *,
    customer_id: str,
    visit_id: str,
    service_date: date,
    preferred_language: str,
    responses: list[str | None],
    waiting_acceptance: bool = False,
    run_id: str | None = None,
) -> GraphState:
    if run_id:
        existing = get_workflow_state(run_id)
        if existing:
            existing.pop("_id", None)
            return GraphState(**existing)
    with SessionLocal() as db:
        customer = db.get(Customer, customer_id)
        visit = db.get(RepairVisit, visit_id)
        if customer is None or visit is None or visit.customer_id != customer_id:
            raise LookupError("customer and visit must exist and belong together")
        if customer.do_not_call:
            responses = ["do not call"]
    state = new_run_state(
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=service_date,
        preferred_language=preferred_language,
        responses=responses,
        waiting_acceptance=waiting_acceptance,
        run_id=run_id,
    )
    return run_simulation(state)


def append_response(state: dict, response: str | None) -> GraphState:
    if state.get("terminal") and not state.get("awaiting_customer"):
        return GraphState(**state)
    state["responses"] = [*state.get("responses", []), response]
    state["terminal"] = False
    state["awaiting_customer"] = False
    return run_simulation(GraphState(**state))


def run_full_day(service_date: date | None = None) -> list[GraphState]:
    target = service_date or settings.resolved_target_service_date()
    with SessionLocal() as db:
        visits = list(
            db.scalars(
                select(RepairVisit)
                .where(RepairVisit.service_date == target)
                .order_by(RepairVisit.id)
            )
        )
        scenarios = [
            ["7", "7", "7"],
            [None, None],
            ["1", "I will not be home tomorrow"],
            ["3", "I may be available sometime after lunch"],
            ["3", "11:00"],
            ["3", "There is a burning smell"],
            ["3", "How much will the repair cost?"],
            ["do not call"],
            ["1"],
            ["1"],
        ]
        customers = {customer.id: customer for customer in db.scalars(select(Customer)).all()}
    results = []
    for visit, responses in zip(visits, scenarios, strict=False):
        customer = customers[visit.customer_id]
        results.append(
            start_interaction(
                customer_id=customer.id,
                visit_id=visit.id,
                service_date=target,
                preferred_language=customer.preferred_language,
                responses=responses,
            )
        )
    return results

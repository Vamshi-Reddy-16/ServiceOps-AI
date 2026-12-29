from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from serviceops_api.config import settings
from serviceops_api.db.models import (
    AllocationStatus,
    FinalScheduleAllocation,
    TechnicianTimeSlot,
)
from serviceops_api.db.mongo import (
    record_call_transcript,
    record_decision_log,
    record_extracted_details,
    record_human_escalation,
    save_workflow_state,
)
from serviceops_api.db.session import SessionLocal
from serviceops_api.services import (
    NotFoundError,
    SchedulingConflictError,
    cancel_visit,
    promote_waiting_customer,
    record_call_response,
    reschedule_visit,
    set_do_not_call,
)
from serviceops_api.workflow.detail import DeterministicDetailAdapter
from serviceops_api.workflow.state import GraphState

EN_PROMPT = "Press 1 to confirm tomorrow's visit, press 2 to cancel, or press 3 to reschedule."
HI_PROMPT = "कल की विज़िट की पुष्टि के लिए 1, रद्द करने के लिए 2, या समय बदलने के लिए 3 दबाएँ।"


def _service_date(value: date | str) -> date:
    return date.fromisoformat(value) if isinstance(value, str) else value


def _history(state: GraphState, node: str, outcome: str, **metadata: Any) -> list[dict[str, Any]]:
    return [
        *state.get("execution_history", []),
        {"node": node, "outcome": outcome, "metadata": metadata},
    ]


def _persist(state: GraphState) -> None:
    serializable = dict(state)
    if isinstance(serializable.get("service_date"), date):
        serializable["service_date"] = serializable["service_date"].isoformat()
    save_workflow_state(serializable)


def _append_transcript(state: GraphState, speaker: str, text: str | None) -> list[dict[str, Any]]:
    return [
        *state.get("conversation_transcript", []),
        {"speaker": speaker, "text": text or "", "language": state.get("preferred_language", "en")},
    ]


def calling_agent(state: GraphState) -> GraphState:
    index = state.get("response_index", 0)
    responses = state.get("responses", [])
    prompt = HI_PROMPT if state.get("preferred_language") == "hi" else EN_PROMPT
    if index >= len(responses):
        state.update(
            current_node="calling_agent",
            customer_message=prompt,
            awaiting_customer=True,
            terminal=True,
        )
        state["execution_history"] = _history(state, "calling_agent", "awaiting_customer")
        _persist(state)
        return state
    response = responses[index]
    state.update(
        response_index=index + 1,
        call_response=response,
        awaiting_customer=False,
        current_node="calling_agent",
    )
    transcript = _append_transcript(state, "customer", response)
    state["conversation_transcript"] = transcript
    text = (response or "").strip()
    lower = text.lower()
    if any(
        token in lower
        for token in ("do not call", "don't call", "stop calling", "कॉल मत", "फोन मत")
    ):
        with SessionLocal.begin() as db:
            set_do_not_call(db, customer_id=state["customer_id"])
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": "do_not_call",
                    "outcome": "do_not_call",
                    "raw_input": text,
                    "notes": "durable preference recorded",
                },
            )
        state.update(
            do_not_call=True,
            action="do_not_call",
            decision="do_not_call",
            decision_reason="Customer requested no further calls.",
            terminal=True,
            customer_message="We will not call you again. Your preference has been recorded.",
        )
        state["persistence_outcomes"] = [
            *state.get("persistence_outcomes", []),
            {"postgres": "call_response_and_do_not_call_saved"},
        ]
    elif response is None or not text:
        attempts = state.get("call_attempts", 0) + 1
        state["call_attempts"] = attempts
        with SessionLocal.begin() as db:
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": "unanswered",
                    "outcome": "unanswered",
                    "raw_input": None,
                    "notes": f"attempt {attempts}",
                },
            )
        state["persistence_outcomes"] = [
            *state.get("persistence_outcomes", []),
            {"postgres": "unanswered_response_saved"},
        ]
        if attempts >= 2:
            state.update(
                validation_issues=["repeated unanswered interaction"],
                human_escalation_status="open",
                customer_message="We could not reach you and will arrange manual follow-up.",
                terminal=False,
            )
        else:
            state.update(
                customer_message="We could not hear a response. Please choose 1, 2, or 3.",
                terminal=False,
                awaiting_customer=True,
            )
    elif text not in {"1", "2", "3"} and text.isdigit():
        attempts = state.get("call_attempts", 0) + 1
        state["call_attempts"] = attempts
        with SessionLocal.begin() as db:
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": text,
                    "outcome": "invalid",
                    "raw_input": text,
                    "notes": f"invalid IVR key attempt {attempts}",
                },
            )
        if attempts >= 3:
            state.update(
                validation_issues=["repeated invalid IVR keys"],
                human_escalation_status="open",
                customer_message="We could not process the responses and will arrange manual follow-up.",
                terminal=False,
            )
        else:
            state.update(
                customer_message="That is not a valid option. Please press 1, 2, or 3.",
                terminal=False,
                awaiting_customer=True,
            )
    elif text in {"1", "2", "3"}:
        action = {"1": "confirm", "2": "cancel", "3": "reschedule"}[text]
        message = {
            "confirm": "Your visit is provisionally confirmed.",
            "cancel": "We will cancel this visit.",
            "reschedule": "Please tell us your preferred time slot.",
        }[action]
        state.update(action=action, customer_message=message, terminal=False)
        with SessionLocal.begin() as db:
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": text,
                    "outcome": action,
                    "raw_input": text,
                    "notes": "IVR selection",
                },
            )
    else:
        state.update(
            action="detail",
            customer_message="Thank you. We will use that information to review the visit.",
            terminal=False,
        )
        with SessionLocal.begin() as db:
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": "free_text",
                    "outcome": "detail_input",
                    "raw_input": text,
                    "notes": "customer statement",
                },
            )
    record_call_transcript(
        customer_id=state["customer_id"],
        visit_id=state["visit_id"],
        run_id=state["run_id"],
        transcript=transcript,
    )
    state["execution_history"] = _history(
        state, "calling_agent", "response_processed", response_index=index
    )
    _persist(state)
    return state


def detail_agent(state: GraphState) -> GraphState:
    index = state.get("response_index", 0)
    if index < len(state.get("responses", [])):
        response = state["responses"][index]
        state["response_index"] = index + 1
        state["call_response"] = response
        state["conversation_transcript"] = _append_transcript(state, "customer", response)
        with SessionLocal.begin() as db:
            record_call_response(
                db,
                visit_id=state["visit_id"],
                run_id=state["run_id"],
                response_index=index,
                payload={
                    "response_key": "free_text",
                    "outcome": "detail_input",
                    "raw_input": response,
                    "notes": "detail collection response",
                },
            )
    extraction = DeterministicDetailAdapter().extract(state.get("call_response"))
    details = extraction.model_dump()
    issues = list(details.pop("issues", []))
    previous = state.get("extracted_details", {})
    if previous.get("availability") == "available" and extraction.availability == "unavailable":
        issues.append("later customer statement contradicts earlier availability")
    state.update(
        extracted_details=details,
        validation_issues=issues,
        urgency=extraction.urgency,
        requested_time_slot=extraction.preferred_time_slot,
        do_not_call=extraction.do_not_call,
        current_node="detail_agent",
        customer_message="We have captured the details.",
        terminal=False,
    )
    record_extracted_details(
        customer_id=state["customer_id"],
        visit_id=state["visit_id"],
        run_id=state["run_id"],
        details={**details, "validation_issues": issues},
    )
    state["execution_history"] = _history(
        state, "detail_agent", "details_extracted", issues=issues, urgency=extraction.urgency
    )
    _persist(state)
    return state


def decision_agent(state: GraphState) -> GraphState:
    action = state.get("action")
    reason = ""
    try:
        with SessionLocal.begin() as db:
            if action == "confirm":
                if state.get("validation_issues"):
                    raise SchedulingConflictError("confirmation has unresolved validation issues")
                state.update(
                    decision="confirmed",
                    decision_reason="Customer confirmed the existing allocation.",
                    customer_message="Your appliance repair visit is confirmed.",
                    terminal=True,
                )
            elif action == "cancel":
                old_slot = db.scalar(
                    select(FinalScheduleAllocation.slot_id).where(
                        FinalScheduleAllocation.visit_id == state["visit_id"],
                        FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
                    )
                )
                cancel_visit(
                    db, visit_id=state["visit_id"], reason="customer_cancelled_in_simulation"
                )
                promoted = (
                    promote_waiting_customer(
                        db,
                        slot_id=old_slot,
                        accepted=state.get("waiting_acceptance", False),
                        reason="promoted_after_customer_cancellation",
                    )
                    if old_slot
                    else None
                )
                state.update(
                    decision="cancelled",
                    decision_reason="Customer requested cancellation; active slot released.",
                    customer_message="Your visit has been cancelled.",
                    terminal=True,
                )
                if promoted:
                    state["decision_reason"] += (
                        " Eligible waiting-list customer accepted the released slot."
                    )
                    state["persistence_outcomes"] = [
                        *state.get("persistence_outcomes", []),
                        {"postgres": "waiting_customer_promoted", "promoted_visit_id": promoted.id},
                    ]
            elif action == "reschedule":
                requested = state.get("requested_time_slot")
                if not requested:
                    raise SchedulingConflictError("no explicit preferred slot was provided")
                start = requested[:5]
                slots = db.scalars(
                    select(TechnicianTimeSlot)
                    .where(TechnicianTimeSlot.service_date == _service_date(state["service_date"]))
                    .order_by(TechnicianTimeSlot.starts_at)
                ).all()
                local_zone = ZoneInfo(settings.service_timezone)
                candidates = [
                    slot
                    for slot in slots
                    if slot.starts_at.astimezone(local_zone).strftime("%H:%M") == start
                ]
                if not candidates:
                    raise SchedulingConflictError("requested slot does not exist")
                available_candidates = [
                    candidate
                    for candidate in candidates
                    if not db.scalar(
                        select(FinalScheduleAllocation.id).where(
                            FinalScheduleAllocation.slot_id == candidate.id,
                            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
                        )
                    )
                ]
                if not available_candidates:
                    alternatives = [
                        s.starts_at.astimezone(local_zone).strftime("%H:%M")
                        for s in slots
                        if not db.scalar(
                            select(FinalScheduleAllocation.id).where(
                                FinalScheduleAllocation.slot_id == s.id,
                                FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
                            )
                        )
                    ][:3]
                    state.update(
                        alternatives=alternatives,
                        validation_issues=[f"requested slot {start} is occupied"],
                        human_escalation_status="open",
                        terminal=False,
                        customer_message=f"That slot is occupied. Available alternatives: {', '.join(alternatives)}.",
                    )
                    raise SchedulingConflictError("requested slot is occupied")
                slot = available_candidates[0]
                reschedule_visit(
                    db,
                    visit_id=state["visit_id"],
                    new_slot_id=slot.id,
                    reason="customer_rescheduled_in_simulation",
                )
                state.update(
                    decision="rescheduled",
                    decision_reason=f"Customer accepted available slot {start}.",
                    customer_message=f"Your visit was rescheduled to {start}.",
                    terminal=True,
                )
            else:
                raise SchedulingConflictError("no supported scheduling action")
    except (NotFoundError, SchedulingConflictError) as exc:
        if state.get("human_escalation_status") != "open":
            state["validation_issues"] = [*state.get("validation_issues", []), str(exc)]
            state["human_escalation_status"] = "open"
        state["decision_reason"] = state.get("decision_reason") or str(exc)
        reason = str(exc)
    if state.get("decision"):
        reason = state["decision_reason"] or "deterministic scheduling decision"
        record_decision_log(
            customer_id=state["customer_id"],
            visit_id=state["visit_id"],
            run_id=state["run_id"],
            decision=state["decision"],
            reason=reason,
        )
    state["execution_history"] = _history(
        state,
        "decision_agent",
        "decision_recorded" if state.get("decision") else "decision_escalated",
        reason=reason,
    )
    _persist(state)
    return state


def human_handoff(state: GraphState) -> GraphState:
    reason = "; ".join(state.get("validation_issues", [])) or "manual review required"
    if state.get("urgency") == "high":
        state["customer_message"] = (
            "For safety, stop using the appliance and unplug it if safe to do so. A human specialist will follow up immediately."
        )
    state.update(
        human_escalation_status="open",
        terminal=True,
        decision="escalated_to_human",
        decision_reason=reason,
        current_node="human_handoff",
    )
    record_human_escalation(
        customer_id=state["customer_id"],
        visit_id=state["visit_id"],
        run_id=state["run_id"],
        reason=reason,
    )
    record_decision_log(
        customer_id=state["customer_id"],
        visit_id=state["visit_id"],
        run_id=state["run_id"],
        decision="escalated_to_human",
        reason=reason,
    )
    state["execution_history"] = _history(
        state, "human_handoff", "escalation_persisted", reason=reason
    )
    _persist(state)
    return state


def route_after_call(state: GraphState) -> str:
    if state.get("human_escalation_status") == "open":
        return "human_handoff"
    if state.get("terminal"):
        return END
    if state.get("awaiting_customer") and state.get("response_index", 0) < len(
        state.get("responses", [])
    ):
        return "calling_agent"
    if state.get("action") in {"confirm", "cancel", "reschedule", "detail"}:
        return (
            "detail_agent"
            if state.get("response_index", 0) < len(state.get("responses", []))
            else "decision_agent"
        )
    return END


def route_after_detail(state: GraphState) -> str:
    details = state.get("extracted_details", {})
    if (
        state.get("urgency") == "high"
        or details.get("safety_concern")
        or details.get("unsupported_question")
        or state.get("validation_issues")
    ):
        return "human_handoff"
    return "decision_agent"


def route_after_decision(state: GraphState) -> str:
    return "human_handoff" if state.get("human_escalation_status") == "open" else END


def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("calling_agent", calling_agent)
    graph.add_node("detail_agent", detail_agent)
    graph.add_node("decision_agent", decision_agent)
    graph.add_node("human_handoff", human_handoff)
    graph.add_edge(START, "calling_agent")
    graph.add_conditional_edges(
        "calling_agent",
        route_after_call,
        {
            "calling_agent": "calling_agent",
            "detail_agent": "detail_agent",
            "decision_agent": "decision_agent",
            "human_handoff": "human_handoff",
            END: END,
        },
    )
    graph.add_conditional_edges(
        "detail_agent",
        route_after_detail,
        {"decision_agent": "decision_agent", "human_handoff": "human_handoff"},
    )
    graph.add_conditional_edges(
        "decision_agent", route_after_decision, {"human_handoff": "human_handoff", END: END}
    )
    graph.add_edge("human_handoff", END)
    return graph.compile()


compiled_graph = build_graph()


def new_run_state(
    *,
    customer_id: str,
    visit_id: str,
    service_date: date,
    preferred_language: str,
    responses: list[str | None],
    waiting_acceptance: bool = False,
    run_id: str | None = None,
) -> GraphState:
    return GraphState(
        run_id=run_id or f"run-{uuid4().hex}",
        customer_id=customer_id,
        visit_id=visit_id,
        service_date=service_date,
        preferred_language="hi" if preferred_language == "hi" else "en",
        responses=responses,
        response_index=0,
        conversation_transcript=[],
        extracted_details={},
        validation_issues=[],
        urgency="normal",
        do_not_call=False,
        human_escalation_status="not_required",
        persistence_outcomes=[],
        execution_history=[],
        current_node="",
        customer_message="",
        action=None,
        call_attempts=0,
        awaiting_customer=False,
        terminal=False,
        waiting_acceptance=waiting_acceptance,
        alternatives=[],
    )


def run_simulation(state: GraphState) -> GraphState:
    return compiled_graph.invoke(state)
